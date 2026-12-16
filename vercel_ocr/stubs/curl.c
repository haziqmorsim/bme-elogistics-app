/* 1C82 · stand-in for libcurl: Tesseract uses it only to fetch an image from a URL, which this app never asks for. */
#include <stddef.h>
void *curl_easy_init(void){return NULL;}
void curl_easy_cleanup(void *h){(void)h;}
int curl_easy_perform(void *h){(void)h;return 1;}
int curl_easy_setopt(void *h,int o,...){(void)h;(void)o;return 1;}
const char *curl_easy_strerror(int c){(void)c;return "URL input is not available in this build";}
char *curl_version(void){return (char*)"libcurl (not included)";}
