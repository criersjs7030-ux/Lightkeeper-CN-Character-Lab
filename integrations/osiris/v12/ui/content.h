/* Presentation only. Current levels come from the practice server's h113 record. */
#include "level_data.h"
typedef struct{int l,t,r,b;const WCHAR *text;} SlotTile;
static const SlotTile tags[]={
    {910,134,1030,180,L"奥西里斯"},
    {382,548,584,623,L"亡者之书"},
    {200,12,276,54,L"奥西里斯"}
};
static const WCHAR *const skillTitle[]={L"焚",L"禁",L"凤凰冲击",L"烈日投影",L"幻影射击",L"优雅恢复",L"禁忌之词",L"亡者之书"};
enum {TAG_BASE=9,TAG_END=12,SHEET_BASE=12,SHEET_END=20,MAXMODE=54};
typedef struct{int level,target,compact,old,compare;} Appearance;
static Appearance live;
