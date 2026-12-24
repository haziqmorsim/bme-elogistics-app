-- 001-create-tables.sql : the tables of BoilerMech Logistics (elogistic) for SQL Server 2019 or later.
-- Run once, as an administrator, in the app's own new database (deployment guide, step C8):
--   sqlcmd -S 127.0.0.1,1433 -E -b -d elogistic_db -i 001-create-tables.sql
-- The app itself never creates or changes a table: its login may only read and write rows.
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
GO
-- a person reading a page never waits for another one who is saving
ALTER DATABASE CURRENT SET READ_COMMITTED_SNAPSHOT ON WITH ROLLBACK IMMEDIATE;
GO

CREATE TABLE dbo.[app_state] (
  [id] INT NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [saved_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_app_state] PRIMARY KEY CLUSTERED ([id]),
  CONSTRAINT [ck_app_state_id] CHECK ([id] = 1)
);
GO
CREATE TABLE dbo.[baseline_fees] (
  [id] INT NOT NULL,
  [shipment] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [supplier] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [stage] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [code] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [basis] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [invoice_ref] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [invoice_date] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [net_rm] FLOAT(53) NULL,
  [sst_rm] FLOAT(53) NULL,
  [gross_rm] FLOAT(53) NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_baseline_fees] PRIMARY KEY CLUSTERED ([id])
);
CREATE INDEX [idx_fees_basis] ON dbo.[baseline_fees] ([basis]);
CREATE INDEX [idx_fees_shipment] ON dbo.[baseline_fees] ([shipment]);
CREATE INDEX [idx_fees_stage] ON dbo.[baseline_fees] ([stage], [code]);
GO
CREATE TABLE dbo.[bm_ai_ocr_usage] (
  [month] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [pages] INT NOT NULL,
  CONSTRAINT [pk_bm_ai_ocr_usage] PRIMARY KEY CLUSTERED ([month])
);
GO
CREATE TABLE dbo.[bm_app_settings] (
  [key] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [value] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_app_settings] PRIMARY KEY CLUSTERED ([key])
);
GO
CREATE TABLE dbo.[bm_backup_claims] (
  [day] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_backup_claims] PRIMARY KEY CLUSTERED ([day])
);
GO
CREATE TABLE dbo.[bm_change_audit] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [event_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [entity_type] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [entity_id] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [action] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [actor_user_id] BIGINT NULL,
  [actor_name] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [actor_role] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [before_json] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [after_json] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [detail_json] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  CONSTRAINT [pk_bm_change_audit] PRIMARY KEY CLUSTERED ([id])
);
CREATE INDEX [idx_bm_audit_entity] ON dbo.[bm_change_audit] ([entity_type], [entity_id], [id]);
GO
CREATE TABLE dbo.[bm_cloud_files] (
  [path] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [sha256] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [size_bytes] BIGINT NOT NULL,
  [uploaded_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [deleted_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  CONSTRAINT [pk_bm_cloud_files] PRIMARY KEY NONCLUSTERED ([path])
);
GO
CREATE TABLE dbo.[bm_data_imports] (
  [import_key] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [done_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [detail] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_data_imports] PRIMARY KEY CLUSTERED ([import_key])
);
GO
CREATE TABLE dbo.[bm_deliveries] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [dl_no] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [status] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_deliveries] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_delivery_link_devices] (
  [link_id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [device_hash] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [info] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [bound_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_delivery_link_devices] PRIMARY KEY CLUSTERED ([link_id])
);
GO
CREATE TABLE dbo.[bm_delivery_links] (
  [token_hash] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [link_id] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [delivery_id] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_by_id] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [expires_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [auto_stop] INT NOT NULL,
  [label] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [revoked_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [revoked_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [last_used_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [uses] INT NOT NULL,
  CONSTRAINT [pk_bm_delivery_links] PRIMARY KEY CLUSTERED ([token_hash])
);
GO
CREATE TABLE dbo.[bm_egress_stats] (
  [hour] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [label] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [bytes] BIGINT CONSTRAINT [df_bm_egress_stats_bytes] DEFAULT 0 NOT NULL,
  [calls] BIGINT CONSTRAINT [df_bm_egress_stats_calls] DEFAULT 0 NOT NULL,
  [host] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_egress_stats_host] DEFAULT N'' NOT NULL,
  CONSTRAINT [pk_bm_egress_stats] PRIMARY KEY NONCLUSTERED ([hour], [label], [host])
);
GO
CREATE TABLE dbo.[bm_fee_aliases] (
  [alias] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [fee_type] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [added_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_fee_aliases] PRIMARY KEY NONCLUSTERED ([alias])
);
GO
CREATE TABLE dbo.[bm_fixed_prices] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [kind] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [supplier] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_fixed_prices_updated_by] DEFAULT N'' NOT NULL,
  CONSTRAINT [pk_bm_fixed_prices] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_heartbeat] (
  [id] INT NOT NULL,
  [at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_heartbeat] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_invitations] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [email] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [display_name] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [role] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [permissions] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [token_hash] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [status] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_invitations_status] DEFAULT N'pending' NOT NULL,
  [invited_by] BIGINT NULL,
  [invited_at] BIGINT NOT NULL,
  [expires_at] BIGINT NOT NULL,
  [sent_at] BIGINT NULL,
  [accepted_at] BIGINT NULL,
  [user_id] BIGINT NULL,
  [mail_status] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  CONSTRAINT [pk_bm_invitations] PRIMARY KEY CLUSTERED ([id]),
  CONSTRAINT [uq_bm_invitations_token_hash] UNIQUE NONCLUSTERED ([token_hash])
);
GO
CREATE TABLE dbo.[bm_invoice_memory] (
  [kind] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [supplier] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [mkey] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [value] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [uses] INT CONSTRAINT [df_bm_invoice_memory_uses] DEFAULT 1 NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_invoice_memory] PRIMARY KEY NONCLUSTERED ([kind], [supplier], [mkey])
);
GO
CREATE TABLE dbo.[bm_invoice_verifications] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [quote_id] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [invoice_ref] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [supplier_id] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_invoice_verifications] PRIMARY KEY CLUSTERED ([id])
);
CREATE INDEX [idx_bm_verify_quote] ON dbo.[bm_invoice_verifications] ([quote_id]);
GO
CREATE TABLE dbo.[bm_job_budget_log] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [kind] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [job] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [to_job] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_job_budget_log_to_job] DEFAULT N'' NOT NULL,
  [sen] BIGINT NOT NULL,
  [note] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_job_budget_log_note] DEFAULT N'' NOT NULL,
  [job_name] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_job_budget_log_job_name] DEFAULT N'' NOT NULL,
  [to_name] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_job_budget_log_to_name] DEFAULT N'' NOT NULL,
  [by_id] BIGINT NULL,
  [by_name] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_job_budget_log_by_name] DEFAULT N'' NOT NULL,
  [at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_job_budget_log] PRIMARY KEY CLUSTERED ([id])
);
CREATE INDEX [idx_bm_job_budget_job] ON dbo.[bm_job_budget_log] ([job]);
CREATE INDEX [idx_bm_job_budget_to] ON dbo.[bm_job_budget_log] ([to_job]);
GO
CREATE TABLE dbo.[bm_journey_guide] (
  [code] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_journey_guide] PRIMARY KEY CLUSTERED ([code])
);
GO
CREATE TABLE dbo.[bm_lorry_fleet] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_lorry_fleet_payload] DEFAULT N'[]' NOT NULL,
  [saved_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_lorry_fleet_saved_at] DEFAULT N'' NOT NULL,
  [saved_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_lorry_fleet_saved_by] DEFAULT N'' NOT NULL,
  CONSTRAINT [pk_bm_lorry_fleet] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_lorry_quotes] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [supplier] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [valid_until] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_lorry_quotes_valid_until] DEFAULT N'' NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_lorry_quotes_updated_by] DEFAULT N'' NOT NULL,
  CONSTRAINT [pk_bm_lorry_quotes] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_mail_log] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [recipient] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [subject] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [kind] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [status] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [detail] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_mail_log_detail] DEFAULT N'' NOT NULL,
  CONSTRAINT [pk_bm_mail_log] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_migrations] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [done_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [detail] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  CONSTRAINT [pk_bm_migrations] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_notifications] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [user_id] BIGINT NOT NULL,
  [kind] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [ref_id] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [stage] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [title] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [body] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [actor_name] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_notifications_actor_name] DEFAULT N'' NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [read_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [email_status] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_notifications_email_status] DEFAULT N'off' NOT NULL,
  CONSTRAINT [pk_bm_notifications] PRIMARY KEY CLUSTERED ([id])
);
CREATE INDEX [idx_bm_notifications_user] ON dbo.[bm_notifications] ([user_id], [id]);
GO
CREATE TABLE dbo.[bm_ocr_cache] (
  [key] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [text] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_ocr_cache] PRIMARY KEY NONCLUSTERED ([key])
);
GO
CREATE TABLE dbo.[bm_onedrive_files] (
  [sha256] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [kind] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [item_id] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [name] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [size_bytes] BIGINT NOT NULL,
  [saved_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [only_copy] INT CONSTRAINT [df_bm_onedrive_files_only_copy] DEFAULT 0 NOT NULL,
  CONSTRAINT [pk_bm_onedrive_files] PRIMARY KEY CLUSTERED ([sha256])
);
GO
CREATE TABLE dbo.[bm_packing_list_drafts] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [list_id] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [draft_no] INT NOT NULL,
  [file] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_drafts_file] DEFAULT N'' NOT NULL,
  [totals] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_drafts_totals] DEFAULT N'{}' NOT NULL,
  [packages] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_drafts_packages] DEFAULT N'' NOT NULL,
  [saved_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_drafts_saved_at] DEFAULT N'' NOT NULL,
  [saved_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_drafts_saved_by] DEFAULT N'' NOT NULL,
  CONSTRAINT [pk_bm_packing_list_drafts] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_packing_list_history] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [label] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [file] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_history_file] DEFAULT N'' NOT NULL,
  [info] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_history_info] DEFAULT N'{}' NOT NULL,
  [totals] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_history_totals] DEFAULT N'{}' NOT NULL,
  [packages] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_history_packages] DEFAULT N'[]' NOT NULL,
  [saved_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [saved_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_history_saved_by] DEFAULT N'' NOT NULL,
  CONSTRAINT [pk_bm_packing_list_history] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_packing_list_state] (
  [list_id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [draft_no] INT CONSTRAINT [df_bm_packing_list_state_draft_no] DEFAULT 1 NOT NULL,
  [status] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_state_status] DEFAULT N'draft' NOT NULL,
  [changed_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_state_changed_at] DEFAULT N'' NOT NULL,
  [changed_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_list_state_changed_by] DEFAULT N'' NOT NULL,
  [reopened] INT CONSTRAINT [df_bm_packing_list_state_reopened] DEFAULT 0 NOT NULL,
  CONSTRAINT [pk_bm_packing_list_state] PRIMARY KEY CLUSTERED ([list_id])
);
GO
CREATE TABLE dbo.[bm_packing_photo_sets] (
  [list_id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_photo_sets_updated_by] DEFAULT N'' NOT NULL,
  CONSTRAINT [pk_bm_packing_photo_sets] PRIMARY KEY CLUSTERED ([list_id])
);
GO
CREATE TABLE dbo.[bm_packing_store] (
  [kind] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [k] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [v] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_store_v] DEFAULT N'{}' NOT NULL,
  [actor] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_packing_store_actor] DEFAULT N'' NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_packing_store] PRIMARY KEY NONCLUSTERED ([kind], [k])
);
GO
CREATE TABLE dbo.[bm_password_resets] (
  [user_id] BIGINT NOT NULL,
  [token_hash] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [expires_at] BIGINT NOT NULL,
  [requested_at] BIGINT CONSTRAINT [df_bm_password_resets_requested_at] DEFAULT 0 NOT NULL,
  [failed_attempts] INT CONSTRAINT [df_bm_password_resets_failed_attempts] DEFAULT 0 NOT NULL,
  CONSTRAINT [pk_bm_password_resets] PRIMARY KEY CLUSTERED ([user_id])
);
GO
CREATE TABLE dbo.[bm_place_cache] (
  [key] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_place_cache] PRIMARY KEY NONCLUSTERED ([key])
);
GO
CREATE TABLE dbo.[bm_private_evidence_blobs] (
  [sha256] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [data] VARBINARY(MAX) NOT NULL,
  [size_bytes] BIGINT NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_private_evidence_blobs] PRIMARY KEY CLUSTERED ([sha256])
);
GO
CREATE TABLE dbo.[bm_quotation_presets] (
  [user_id] BIGINT NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_quotation_presets] PRIMARY KEY CLUSTERED ([user_id])
);
GO
CREATE TABLE dbo.[bm_quote_fee_alias] (
  [phrase] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [target] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [label] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [supplier] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_quote_fee_alias_supplier] DEFAULT N'' NOT NULL,
  [uses] INT CONSTRAINT [df_bm_quote_fee_alias_uses] DEFAULT 1 NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_quote_fee_alias] PRIMARY KEY NONCLUSTERED ([phrase], [target])
);
GO
CREATE TABLE dbo.[bm_quote_records] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_quote_records] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_quote_template_summaries] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [summary] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_quote_template_summaries] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_registration_requests] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [username] NVARCHAR(850) COLLATE Latin1_General_100_CI_AS_KS_WS_SC NOT NULL,
  [display_name] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [email] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [password_salt] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [password_hash] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [tracking_hash] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [status] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_registration_requests_status] DEFAULT N'pending' NOT NULL,
  [requested_at] BIGINT NOT NULL,
  [reviewed_at] BIGINT NULL,
  [reviewed_by] BIGINT NULL,
  [review_note] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [user_id] BIGINT NULL,
  [email_verified] INT CONSTRAINT [df_bm_registration_requests_email_verified] DEFAULT 0 NOT NULL,
  [verification_hash] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [verification_salt] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [verification_expires_at] BIGINT NULL,
  [verification_attempts] INT CONSTRAINT [df_bm_registration_requests_verification_attempts] DEFAULT 0 NOT NULL,
  [verification_sent_at] BIGINT NULL,
  CONSTRAINT [pk_bm_registration_requests] PRIMARY KEY CLUSTERED ([id]),
  CONSTRAINT [uq_bm_registration_requests_tracking_hash] UNIQUE NONCLUSTERED ([tracking_hash]),
  CONSTRAINT [ck_bm_registration_requests_status] CHECK ([status] IN (N'pending', N'approved', N'rejected'))
);
CREATE INDEX [idx_bm_registration_status] ON dbo.[bm_registration_requests] ([status], [requested_at]);
CREATE UNIQUE INDEX [idx_bm_registration_pending_username] ON dbo.[bm_registration_requests] ([username]) WHERE [status] = N'pending';
GO
CREATE TABLE dbo.[bm_removed_quote_fees] (
  [source] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [ref] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [removed_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL
);
GO
CREATE TABLE dbo.[bm_road_km] (
  [pair_key] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [origin] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [dest] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [origin_query] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [dest_query] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [origin_point] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [dest_point] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [km] FLOAT(53) NULL,
  [minutes] FLOAT(53) NULL,
  [status] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [source] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [confirmed] INT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [updated_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  CONSTRAINT [pk_bm_road_km] PRIMARY KEY NONCLUSTERED ([pair_key])
);
GO
CREATE TABLE dbo.[bm_scan_page_results] (
  [ref] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [page] INT NOT NULL,
  [result] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_scan_page_results] PRIMARY KEY CLUSTERED ([ref], [page])
);
GO
CREATE TABLE dbo.[bm_scan_source_pages] (
  [ref] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [page] INT NOT NULL,
  [data] VARBINARY(MAX) NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_scan_source_pages] PRIMARY KEY CLUSTERED ([ref], [page])
);
GO
CREATE TABLE dbo.[bm_scan_sources] (
  [ref] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [data] VARBINARY(MAX) NOT NULL,
  [name] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [pages] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_scan_sources] PRIMARY KEY CLUSTERED ([ref])
);
GO
CREATE TABLE dbo.[bm_schema_stamp] (
  [id] INT NOT NULL,
  [stamp] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_schema_stamp] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_sessions] (
  [token_hash] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [user_id] BIGINT NOT NULL,
  [csrf_hash] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [expires_at] INT NOT NULL,
  CONSTRAINT [pk_bm_sessions] PRIMARY KEY CLUSTERED ([token_hash])
);
CREATE INDEX [idx_bm_sessions_user] ON dbo.[bm_sessions] ([user_id]);
GO
CREATE TABLE dbo.[bm_snapshots] (
  [key] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [version] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [data] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_snapshots] PRIMARY KEY CLUSTERED ([key])
);
GO
CREATE TABLE dbo.[bm_stamp_glyphs] (
  [ch] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [vec] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_stamp_glyphs] PRIMARY KEY NONCLUSTERED ([ch], [vec])
);
GO
CREATE TABLE dbo.[bm_supplier_quote_registry] (
  [key] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [kind] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [quotation_id] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_supplier_quote_registry_quotation_id] DEFAULT N'' NOT NULL,
  [supplier] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_supplier_quote_registry_supplier] DEFAULT N'' NOT NULL,
  [quote_ref] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_supplier_quote_registry_quote_ref] DEFAULT N'' NOT NULL,
  [trip_id] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_supplier_quote_registry_trip_id] DEFAULT N'' NOT NULL,
  [used_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_supplier_quote_registry_used_by] DEFAULT N'' NOT NULL,
  [used_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_supplier_quote_registry] PRIMARY KEY NONCLUSTERED ([key])
);
GO
CREATE TABLE dbo.[bm_trip_requests] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_trip_requests] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[bm_upload_parts] (
  [ref] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [idx] INT NOT NULL,
  [total] INT NOT NULL,
  [data] VARBINARY(MAX) NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_upload_parts] PRIMARY KEY CLUSTERED ([ref], [idx])
);
GO
CREATE TABLE dbo.[bm_users] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [username] NVARCHAR(850) COLLATE Latin1_General_100_CI_AS_KS_WS_SC NOT NULL,
  [display_name] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [password_salt] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [password_hash] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [role] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [permissions] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [active] INT CONSTRAINT [df_bm_users_active] DEFAULT 1 NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [email] NVARCHAR(850) COLLATE Latin1_General_100_CI_AS_KS_WS_SC NULL,
  [department] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_users_department] DEFAULT N'' NOT NULL,
  [job_title] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_bm_users_job_title] DEFAULT N'' NOT NULL,
  [last_sign_in] BIGINT NULL,
  [auth_id] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  CONSTRAINT [pk_bm_users] PRIMARY KEY CLUSTERED ([id]),
  CONSTRAINT [uq_bm_users_username] UNIQUE NONCLUSTERED ([username]),
  CONSTRAINT [ck_bm_users_role] CHECK ([role] IN (N'admin', N'user', N'manager', N'coo'))
);
CREATE UNIQUE INDEX [idx_bm_users_email_unique] ON dbo.[bm_users] ([email]) WHERE [email] IS NOT NULL;
CREATE UNIQUE INDEX [idx_bm_users_auth_id] ON dbo.[bm_users] ([auth_id]) WHERE [auth_id] IS NOT NULL;
GO
CREATE TABLE dbo.[bm_verification_support] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [verification_id] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [fee_line_id] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [doc_type] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [filename] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [sha256] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [size_bytes] BIGINT NOT NULL,
  [uploaded_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [uploaded_by] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_verification_support] PRIMARY KEY CLUSTERED ([id])
);
CREATE INDEX [idx_bm_support_line] ON dbo.[bm_verification_support] ([verification_id], [fee_line_id]);
GO
CREATE TABLE dbo.[bm_work_order_settings] (
  [key] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [value] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_work_order_settings] PRIMARY KEY CLUSTERED ([key])
);
GO
CREATE TABLE dbo.[bm_work_orders] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [wo_no] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [status] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_bm_work_orders] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[invoice_pdf_library] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [original_name] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [file_hash] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [storage_name] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [size_bytes] INT NOT NULL,
  [pages] INT NOT NULL,
  [uploaded_utc] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_invoice_pdf_library] PRIMARY KEY CLUSTERED ([id]),
  CONSTRAINT [uq_invoice_pdf_library_original_name_file_hash] UNIQUE NONCLUSTERED ([original_name], [file_hash]),
  CONSTRAINT [uq_invoice_pdf_library_storage_name] UNIQUE NONCLUSTERED ([storage_name])
);
CREATE INDEX [invoice_pdf_name] ON dbo.[invoice_pdf_library] ([original_name]);
GO
CREATE TABLE dbo.[invoice_pdf_source_links] (
  [source_reference] NVARCHAR(850) COLLATE Latin1_General_100_CI_AS_KS_WS_SC NOT NULL,
  [document_id] BIGINT NOT NULL,
  [verified_utc] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_invoice_pdf_source_links] PRIMARY KEY NONCLUSTERED ([source_reference])
);
GO
CREATE TABLE dbo.[land_import_history] (
  [id] INT IDENTITY(1,1) NOT NULL,
  [source_file] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [file_sha] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [imported_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [inserted] INT NULL,
  [updated] INT NULL,
  [unchanged] INT NULL,
  [sheet_counts] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  CONSTRAINT [pk_land_import_history] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[land_records] (
  [id] INT IDENTITY(1,1) NOT NULL,
  [sheet] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [row_key] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [source_file] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [source_row] INT NOT NULL,
  [project_no] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [invoice_no] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [do_no] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [supplier] NVARCHAR(850) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [origin] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [destination] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [origin_company] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [destination_company] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [lorry_type] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [tonnage_t] FLOAT(53) NULL,
  [length_ft] FLOAT(53) NULL,
  [distance_km] FLOAT(53) NULL,
  [lorry_no] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [delivery_date] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [invoice_date] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [quote_rm] FLOAT(53) NULL,
  [invoice_rm] FLOAT(53) NULL,
  [variance_rm] FLOAT(53) NULL,
  [sst_rm] FLOAT(53) NULL,
  [total_rm] FLOAT(53) NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [import_time] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [active] INT CONSTRAINT [df_land_records_active] DEFAULT 1 NOT NULL,
  CONSTRAINT [pk_land_records] PRIMARY KEY CLUSTERED ([id]),
  CONSTRAINT [uq_land_records_sheet_source_file_row_key] UNIQUE NONCLUSTERED ([sheet], [source_file], [row_key])
);
CREATE INDEX [land_invoice_idx] ON dbo.[land_records] ([invoice_no]);
CREATE INDEX [land_project_idx] ON dbo.[land_records] ([project_no]);
CREATE INDEX [land_sheet_idx] ON dbo.[land_records] ([sheet]);
CREATE INDEX [land_supplier_idx] ON dbo.[land_records] ([supplier]);
GO
CREATE TABLE dbo.[land_service_classifications] (
  [sheet] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [row_key] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [service_code] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [confirmed_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_land_service_classifications] PRIMARY KEY NONCLUSTERED ([sheet], [row_key])
);
GO
CREATE TABLE dbo.[quotation_documents] (
  [id] NVARCHAR(450) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [updated_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_quotation_documents] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[state_backups] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [saved_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_state_backups] PRIMARY KEY CLUSTERED ([id])
);
GO
CREATE TABLE dbo.[supplier_submissions] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [supplier] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [project] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [reference] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [status] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [payload] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [supplier_confirmed_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [reviewer] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_supplier_submissions_reviewer] DEFAULT N'' NULL,
  [manager] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_supplier_submissions_manager] DEFAULT N'' NULL,
  [approved_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_supplier_submissions_approved_at] DEFAULT N'' NULL,
  [imported_ids] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC CONSTRAINT [df_supplier_submissions_imported_ids] DEFAULT N'[]' NULL,
  [created_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_supplier_submissions] PRIMARY KEY CLUSTERED ([id])
);
CREATE INDEX [idx_supplier_project] ON dbo.[supplier_submissions] ([project], [status]);
GO
CREATE TABLE dbo.[bm_account_changes] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [at] NVARCHAR(40) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [by_user] BIGINT NULL,
  [whom] NVARCHAR(200) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [what] NVARCHAR(400) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  CONSTRAINT [pk_bm_account_changes] PRIMARY KEY CLUSTERED ([id])
);
GO
-- which cells of an Excel workbook were corrected while it was read in
CREATE TABLE dbo.[land_import_corrections] (
  [id] BIGINT IDENTITY(1,1) NOT NULL,
  [source_file] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [file_sha] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [sheet] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [source_row] INT NOT NULL,
  [field] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  [original_value] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [corrected_value] NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NULL,
  [changed_at] NVARCHAR(100) COLLATE Latin1_General_100_CS_AS_KS_WS_SC NOT NULL,
  CONSTRAINT [pk_land_import_corrections] PRIMARY KEY CLUSTERED ([id])
);
GO
ALTER TABLE dbo.[bm_password_resets] ADD CONSTRAINT [fk_bm_password_resets_user_id] FOREIGN KEY ([user_id]) REFERENCES dbo.[bm_users] ([id]) ON DELETE CASCADE;
ALTER TABLE dbo.[bm_quotation_presets] ADD CONSTRAINT [fk_bm_quotation_presets_user_id] FOREIGN KEY ([user_id]) REFERENCES dbo.[bm_users] ([id]) ON DELETE CASCADE;
ALTER TABLE dbo.[bm_sessions] ADD CONSTRAINT [fk_bm_sessions_user_id] FOREIGN KEY ([user_id]) REFERENCES dbo.[bm_users] ([id]);
ALTER TABLE dbo.[invoice_pdf_source_links] ADD CONSTRAINT [fk_invoice_pdf_source_links_document_id] FOREIGN KEY ([document_id]) REFERENCES dbo.[invoice_pdf_library] ([id]);
GO
PRINT 'The tables of elogistic are made.';
GO
