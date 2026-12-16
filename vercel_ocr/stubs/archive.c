/* 1C82 · stand-in for libarchive: Tesseract uses it only for traineddata packed in an archive; ours are plain files,
   so opening always fails and Tesseract reads the plain file as before. */
#include <stddef.h>
#define ARCHIVE_FATAL (-30)
void *archive_read_new(void){return NULL;}
int archive_read_support_filter_all(void *a){(void)a;return ARCHIVE_FATAL;}
int archive_read_support_format_all(void *a){(void)a;return ARCHIVE_FATAL;}
int archive_read_open_filename(void *a,const char *f,size_t b){(void)a;(void)f;(void)b;return ARCHIVE_FATAL;}
int archive_read_next_header(void *a,void **e){(void)a;(void)e;return ARCHIVE_FATAL;}
long archive_read_data(void *a,void *buf,size_t n){(void)a;(void)buf;(void)n;return ARCHIVE_FATAL;}
int archive_read_free(void *a){(void)a;return 0;}
const char *archive_entry_pathname(void *e){(void)e;return "";}
long long archive_entry_size(void *e){(void)e;return 0;}
const char *archive_version_details(void){return "libarchive (not included)";}
