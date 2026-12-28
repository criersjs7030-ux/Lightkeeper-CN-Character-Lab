#include "owner21.h"
#include "selection21.h"
volatile LONG e21_ticket;
extern volatile LONG model_seq;
static B21Selection b21_cards;
static uint64_t b21_revision;
/* Called by the presentation thread only. Never tie a render owner to an icon. */
static Body16Snapshot b21_wire(void) {
    static LONG checkedFrame;
    static Body16Snapshot last;
    static ULONGLONG checked, good;
    static int started;
    ULONGLONG now=GetTickCount64();
    if(started && checkedFrame==model_seq && now-checked<8) return last;
    checkedFrame=model_seq;
    started=1;
    checked=now;
    HANDLE file=CreateFileW(L"runtime\\body16.slot", GENERIC_READ,
        FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if(file!=INVALID_HANDLE_VALUE) {
        unsigned char data[sizeof(Body16Snapshot)+1];
        DWORD count=0;
        BOOL ok=ReadFile(file,data,sizeof data,&count,NULL);
        FILETIME changed={0};
        BOOL haveTime=GetFileTime(file,NULL,NULL,&changed);
        CloseHandle(file);
        if(ok && count==sizeof(Body16Snapshot)) {
            Body16Snapshot next;
            memcpy(&next,data,sizeof next);
            if(body16_valid(next)) {
                if(last.active!=next.active || last.selected!=next.selected || !last.magic)
                    LOGI("Body16 slot active=%08x preview=%08x",next.active,next.selected);
                b21_revision=haveTime?((uint64_t)changed.dwHighDateTime<<32)|changed.dwLowDateTime:0;
                last=next;
                good=now;
                return last;
            }
        }
    }
    /* An incomplete read may not select another actor. Bound the hold time. */
    if(now-good>160 && last.magic) {
        LOGW("Body16 unavailable, using native rendering");
        b21_revision=0;
        memset(&last,0,sizeof last);
    }
    return last;
}
static Body16Snapshot body16_read(void) {
    Body16Snapshot x=b21_wire();
    return b21_effective(&b21_cards,x,b21_revision);
}
static Body16Snapshot b21_frame_card(int mode,int menuProof) {
    Body16Snapshot x=b21_wire();
    return b21_present(&b21_cards,x,b21_revision,GetTickCount64(),mode,menuProof);
}
