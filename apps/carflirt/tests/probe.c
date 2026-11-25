/* Test-only observation of the actual LVGL screen, no alternate renderer. */
#include <emscripten.h>
#include <string.h>
#include "lvgl.h"
static char labels[4096];
static void collect(lv_obj_t *o) {
 if (lv_obj_check_type(o, &lv_label_class)) {
  const char *s=lv_label_get_text(o);int n=strlen(labels);
  if (n+strlen(s)+2<sizeof labels) {strcat(labels,s);strcat(labels,"\n");}
 }
 for (int i=0;i<lv_obj_get_child_count(o);i++) collect(lv_obj_get_child(o,i));
}
EMSCRIPTEN_KEEPALIVE const char *cf_labels(void) { labels[0]=0;collect(lv_screen_active());return labels; }
