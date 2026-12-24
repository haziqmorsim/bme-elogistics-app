'use strict';
// What may go to Claude, and what may come back. A field that is not here is left out; a value that does not fit is refused.
const { z } = require('zod');
const text = z.string();
const cache_control = z.object({ type: z.literal('ephemeral'), ttl: z.enum(['5m', '1h']).optional() }).optional();
// pictures and PDFs travel inside the message: Claude is never sent to an address
const base64 = (types) => z.object({ type: z.literal('base64'), media_type: z.enum(types), data: z.string().regex(/^[A-Za-z0-9+/]+={0,2}$/) });
const textBlock = z.object({ type: z.literal('text'), text, cache_control });
const image = z.object({ type: z.literal('image'), source: base64(['image/jpeg', 'image/png', 'image/gif', 'image/webp']), cache_control });
const document = z.object({ type: z.literal('document'), source: z.union([base64(['application/pdf']), z.object({ type: z.literal('text'), media_type: z.literal('text/plain'), data: text })]), title: text.optional(), context: text.optional(), cache_control });
const thinking = z.object({ type: z.literal('thinking'), thinking: text, signature: text });
const redacted = z.object({ type: z.literal('redacted_thinking'), data: text });
const toolUse = z.object({ type: z.literal('tool_use'), id: text, name: text, input: z.record(z.string(), z.any()), cache_control });
const toolResult = z.object({ type: z.literal('tool_result'), tool_use_id: text, is_error: z.boolean().optional(), content: z.union([text, z.array(z.discriminatedUnion('type', [textBlock, image, document]))]).optional(), cache_control });
const message = z.object({ role: z.enum(['user', 'assistant']), content: z.union([text, z.array(z.discriminatedUnion('type', [textBlock, image, document, thinking, redacted, toolUse, toolResult]))]) });
// only tools that the app runs itself; nothing that lets Claude search the web or run a program
const tool = z.object({ type: z.literal('custom').optional(), name: z.string().regex(/^[A-Za-z0-9_-]{1,128}$/), description: text.optional(), input_schema: z.record(z.string(), z.any()), cache_control });

const request = z.object({
  model: z.string().max(80),
  max_tokens: z.number().int().min(1),
  system: z.union([text, z.array(textBlock)]).optional(),
  messages: z.array(message).min(1).max(2000),
  tools: z.array(tool).max(200).optional(),
  tool_choice: z.object({ type: z.enum(['auto', 'any', 'tool', 'none']), name: text.optional(), disable_parallel_tool_use: z.boolean().optional() }).optional(),
  thinking: z.object({ type: z.enum(['enabled', 'disabled', 'adaptive']), budget_tokens: z.number().int().optional() }).optional(),
  output_config: z.object({ effort: z.enum(['low', 'medium', 'high', 'xhigh', 'max']).optional() }).optional(),
  stop_sequences: z.array(text).max(8).optional(),
  temperature: z.number().min(0).max(1).optional(),
  stream: z.literal(false).optional(),
});

const count = z.number().int().min(0).nullish();
const answer = z.object({
  id: text, type: z.literal('message'), role: z.literal('assistant'), model: text,
  content: z.array(z.discriminatedUnion('type', [z.object({ type: z.literal('text'), text }), thinking, redacted, z.object({ type: z.literal('tool_use'), id: text, name: text, input: z.record(z.string(), z.any()) })])),
  stop_reason: text.nullable(), stop_sequence: text.nullish(),
  usage: z.object({ input_tokens: z.number().int().min(0), output_tokens: z.number().int().min(0), cache_creation_input_tokens: count, cache_read_input_tokens: count }),
});
const where = (error) => [...new Set(error.issues.map((i) => i.path.join('.') || i.message))].slice(0, 5).join(', ');
module.exports = { request, answer, where };
