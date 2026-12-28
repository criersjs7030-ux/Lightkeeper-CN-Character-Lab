#ifndef CN_SUN_SYMBOL_H
#define CN_SUN_SYMBOL_H

/* Monochrome masks in a 100 by 100 design grid. The caller supersamples
   the DIB. Read its colour channels for coverage, not GDI's reserved byte. */
static void sun_mask_path(HDC dc,int side,int brush,int reflect,const POINT *path,int count){
    POINT scaled[48];
    if(count<3 || count>48)return;
    SelectObject(dc,GetStockObject(brush));
    for(int pass=0;pass<=reflect;pass++){
        for(int i=0;i<count;i++){
            scaled[i].x=MulDiv(pass?100-path[i].x:path[i].x,side,100);
            scaled[i].y=MulDiv(path[i].y,side,100);
        }
        Polygon(dc,scaled,count);
    }
}
static void sun_symbol(HDC dc,int side,int index){
    if(!dc || side<=0 || index<0 || index>7)return;
    HGDIOBJ oldpen=SelectObject(dc,GetStockObject(NULL_PEN));
    HGDIOBJ oldbrush=SelectObject(dc,GetStockObject(WHITE_BRUSH));
#define SUN_PATH(brush,mirror,...) do { \
    static const POINT points[]={__VA_ARGS__}; \
    sun_mask_path(dc,side,brush,mirror,points,(int)(sizeof points/sizeof points[0])); \
} while(0)
#define SUN_INK(...) SUN_PATH(WHITE_BRUSH,0,__VA_ARGS__)
#define SUN_CUT(...) SUN_PATH(BLACK_BRUSH,0,__VA_ARGS__)
#define SUN_PAIR(...) SUN_PATH(WHITE_BRUSH,1,__VA_ARGS__)
    switch(index){
    case 0: /* A banking firebird, crest, hooked bill and trailing plumes. */
        SUN_INK({4,8},{25,26},{40,31},{51,45},{48,59},{30,56},{18,49},
                {34,49},{17,42},{9,32},{29,39},{12,25});
        SUN_INK({60,41},{78,28},{94,9},{89,29},{77,41},{92,32},
                {84,46},{72,51},{81,51},{69,59},{54,59});
        SUN_INK({37,12},{56,17},{65,23},{68,30},{66,36},{61,30},{54,30},
                {53,38},{62,47},{63,58},{58,68},{42,79},{30,94},{33,78},
                {46,61},{43,51},{41,40},{45,26},{35,22},{46,22});
        SUN_CUT({49,21},{59,23},{55,26});
        SUN_INK({40,61},{29,76},{16,81},{23,74},{26,65},{21,59});
        SUN_INK({69,63},{69,76},{60,86},{46,91},{58,79},{62,69});
        break;
    case 1: /* Fanned wings behind a votive shield. */
        SUN_PAIR({3,18},{19,27},{30,30},{35,61},{22,57},{16,50},{26,52},
                 {12,43},{8,35},{24,42},{8,29});
        SUN_INK({50,8},{74,23},{70,55},{61,71},{50,90},{39,71},{30,55},{26,23});
        SUN_CUT({50,17},{67,27},{63,53},{50,75},{37,53},{33,27});
        SUN_INK({46,28},{54,28},{54,37},{60,37},{60,45},{54,45},{54,56},
                {46,56},{46,45},{40,45},{40,37},{46,37});
        break;
    case 2: /* Radiant blade with a swept, three-feather guard. */
        SUN_PAIR({3,20},{16,31},{35,39},{39,54},{22,51},{11,43},{26,46},
                 {10,36});
        SUN_PAIR({17,56},{40,60},{48,67},{35,69},{25,65});
        SUN_INK({50,3},{59,26},{56,61},{65,68},{55,70},{54,84},{58,89},
                {50,97},{42,89},{46,84},{45,70},{35,68},{44,61},{41,26});
        SUN_CUT({50,17},{53,29},{50,56},{47,29});
        SUN_PAIR({26,15},{38,24},{37,31},{31,27});
        break;
    case 3: /* The iris is a small eclipse over a tapered lower lid. */
        SUN_INK({4,53},{21,39},{37,32},{50,30},{63,32},{79,39},{96,53},
                {78,68},{62,75},{50,77},{38,75},{22,68});
        SUN_CUT({17,53},{32,43},{50,38},{68,43},{83,53},{68,64},{50,69},{32,64});
        SUN_INK({34,53},{38,42},{50,37},{62,42},{66,53},{62,65},{50,70},{38,65});
        SUN_CUT({43,53},{50,42},{57,53},{50,64});
        SUN_INK({45,24},{50,4},{55,24});
        SUN_PAIR({17,12},{35,25},{26,29});
        SUN_PAIR({6,29},{18,35},{12,40});
        SUN_PAIR({20,89},{27,75},{36,79});
        SUN_INK({45,82},{55,82},{50,95});
        break;
    case 4: /* Seeking bolt, forked fletching and two bent vapour trails. */
        SUN_INK({95,5},{77,52},{71,36},{38,69},{35,81},{15,94},{19,81},
                {6,85},{19,65},{31,62},{64,29},{48,23});
        SUN_INK({7,57},{21,34},{43,33},{56,29},{42,42},{25,42});
        SUN_INK({43,93},{58,76},{58,59},{71,46},{67,59},{66,81});
        SUN_INK({6,29},{24,16},{39,20},{29,24},{22,23});
        break;
    case 5: /* Quill and inset healing cross. */
        SUN_INK({6,94},{22,69},{23,47},{35,30},{35,46},{44,23},{59,15},
                {54,24},{71,10},{93,6},{90,28},{82,42},{90,39},{80,56},
                {66,65},{54,65},{63,70},{42,77},{28,76});
        SUN_CUT({20,80},{38,47},{41,59},{61,59});
        SUN_CUT({58,24},{67,24},{67,34},{77,34},{77,43},{67,43},{67,53},
                {58,53},{58,43},{48,43},{48,34},{58,34});
        break;
    case 6: /* Broken diagonal sigil between two shield flanges. */
        SUN_INK({50,4},{82,39},{50,77},{18,39});
        SUN_CUT({50,15},{72,39},{50,65},{28,39});
        SUN_INK({58,25},{65,33},{56,42},{48,35});
        SUN_INK({44,38},{52,45},{42,55},{35,47});
        SUN_PAIR({5,23},{19,19},{10,36},{26,61},{47,83},{50,95},{26,76},{11,54});
        break;
    case 7: /* Open codex with a star rising above the spine. */
        SUN_PAIR({12,25},{29,29},{39,36},{47,46},{47,77},{33,67},{12,62});
        SUN_PAIR({4,36},{8,39},{8,66},{32,72},{47,83},{50,89},{32,82},{4,76});
        SUN_INK({50,4},{56,20},{72,25},{56,30},{50,45},{44,30},{28,25},{44,20});
        SUN_CUT({50,19},{55,25},{50,31},{45,25});
        break;
    }
#undef SUN_PAIR
#undef SUN_CUT
#undef SUN_INK
#undef SUN_PATH
    SelectObject(dc,oldbrush);
    SelectObject(dc,oldpen);
}
#endif
