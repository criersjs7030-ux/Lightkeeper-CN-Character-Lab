#include "wing20.h"
#include "route_clock28.h"
// Local studio animation. Field and first-person poses retain separate sources.
static void m_emit(VkCommandBuffer cb,mpipe *p,unsigned slot,unsigned flights){
    const VkDeviceSize zero=0;
    M_FN(CmdBindPipeline)(cb,0,p->replacement);
    M_FN(CmdBindDescriptorSets)(cb,0,gpu.layout,0,1,&gpu.set,0,0);
    const float *gem_pose=(const float*)(gpu.pose.data+slot*4096);
    const bool close20=m20_has_studio && gem_pose[31]==1.f;
    VkBuffer mesh=close20?m20_studio.buf:gpu.mesh.buf;
    M_FN(CmdBindVertexBuffers)(cb,0,1,&mesh,&zero);
    M_FN(CmdBindIndexBuffer)(cb,mesh,64*(close20?M20_NV:gpu.nv),VK_INDEX_TYPE_UINT32);
    M_FN(CmdDrawIndexed)(cb,close20?M20_NI:gpu.ni,1,0,0,slot);
    w20_draw(cb,slot,flights);
    // 144 procedural quads for this echo only, including the flying blade.
    if(gem_pose[31]==-40.f)M_FN(CmdDraw)(cb,144*6,1,0,slot+4096);
    if(gem_pose[1011]>.001f){
        unsigned faces=gem_pose[1012]>.5f?4*36*2:4;
        M_FN(CmdDraw)(cb,3*(20+faces),1,0,slot+128);
    }
    M_FN(CmdBindPipeline)(cb,0,mr.pipe);
    for(unsigned j=0;j<2;j++)M_FN(CmdBindDescriptorSets)(cb,0,mr.lay[j],j,1,&mr.s[j],mr.nd[j],mr.dd[j]);
    M_FN(CmdBindVertexBuffers)(cb,0,1,mr.vbo,mr.vb);
    M_FN(CmdBindIndexBuffer)(cb,mr.ibo,mr.ib,mr.it);
}
static const float *m_pose_buffer(size_t bytes){
    // The host provides its current, already bound, local palette.
    return mr.s[0] && v40_bytes==bytes ? v40_palette : NULL;
}
static const float *m_pose(void){return m_pose_buffer(6340);}
#include "idle_pose.h"
#include "idle_motion.h"
#include "offer.h"
#include "crystal.h"
#include "fit.h"
#include "fp_arms.h"
#include "transition17.h"
#include "body18.h"
#include "studio20.h"
#include "ease19.h"
extern volatile LONG m9_orbit_enabled;
#include "orbit_pose.h"
extern volatile LONG osiris_orbit_mdeg;
extern volatile LONG m8_showcase,m8_talent;
extern volatile LONG m8_relic;
#include "owner21.h"
#include "selection21.h"
#include "entry21.h"
extern volatile LONG e21_ticket;
static _Thread_local B21Frame b21_frame;
// Both native card positions can carry a continuing entrance effect.
static bool m_studio(void){
    unsigned state=b21_owner(&b21_frame,model_seq,t17_transitionSlots,model_target)&255;
    return gpu.ready==1 && (state==13||state==14);
}
static bool m_intro(VkCommandBuffer cb,unsigned n,bool indexed){
    if(!m_studio() || cb!=mr.cb || !mr.pipe)return false;
    mpipe p;
    if(!v40_bound(&p))return false;
    static _Thread_local unsigned caption;
    static _Thread_local long frame;
    if(frame!=model_seq){caption=0;frame=model_seq;}
    // The marker is followed either by postprocessing, or by an exact
    // pair of border nine-slices and a text quad. Menu divider counts
    // depend on the selected card and on UI batching.
    if(!indexed && p.vs==0x261d4d47 && p.fs==0xe7a58915 && n==6){
        caption=1;return false;
    }
    if(caption && !indexed && p.vs==0xfbe4dfb5){
        if(caption<=2 && n==54 && p.fs==0x6475f948){caption++;return true;}
        if(caption==3 && n==6 && p.fs==0x7ef0346d){
            caption=0;if(frame%40==0)LOGI("M8 suppressed caption %ld",frame);
            return true;
        }
    }
    caption=0;
    // Sword, ghost and the host actor's particle/ribbon emitters.
    if(n==24264 && (p.vs==0x241f254f||p.vs==0xcf8d1b62))return true;
    if((n==10797||n==378) && (p.vs==0x3e207b6e||p.vs==0xcf8d1b62||p.vs==0xb9fdcb0c))return true;
    if(n==402 && p.vs==0xedccf2cd && p.fs==0x69a0e456)return true;
    if(p.vs==0xde48701f && p.fs==0xa466d9dc && n==6)return true;
    if(p.colors!=1)return false;
    if(!indexed && p.vs==0xab7f1ea9 && p.fs==0x567d29c0 && p.stride==24)return true;
    if(!indexed && n==6 && p.vs==0x536b6d5c && p.fs==0x103a48ff && p.stride==24)return true;
    // The entrance also submits instanced sparks on two six-index quads.
    if(indexed && n==6 && p.stride==8 && p.fs==0x48c31a15 &&
       (p.vs==0xe065ef40||p.vs==0x7712cbd1))return true;
    switch(p.vs){
    case 0x4a3adc11:case 0x57dc2e3e:case 0x95a6416d:case 0xea88678f:
    case 0x491c9fbd:case 0x880fe6db:case 0x0e5c6838:case 0x6caa69a3:
    case 0x67178160:case 0x75fc0788:return true;
    default:return false;
    }
}
// The solar material is a second draw on the actor's exact skinned buffers.
// Confirm the corresponding base draw before substituting geometry. The sword
// and the independent particle systems retain their own draw calls.
typedef struct {long sequence; VkBuffer vb,ib; VkDeviceSize vo,io;} actor_draw;
static _Thread_local actor_draw base_part[3];
static _Thread_local long last_solar;
static int m_part(unsigned n){return n==39021?0:n==4656?1:2;}
#include "field22.h"
// Draw the cutout silhouette using the caller's lighting pass and animation.
// A reduced skeleton can supply its own compact stream of skin weights.
static bool m_cutout(VkCommandBuffer cb,unsigned streams,VkBuffer skin,VkDeviceSize skin_offset,bool double_side){
    if((streams&5)!=5 || !gpu.fire_i || !skin)return false;
    const VkDeviceSize offsets[3]={0,24ull*gpu.fire_v,skin_offset};
    const VkBuffer buffers[3]={gpu.solar.buf,gpu.solar.buf,skin};
    for(unsigned j=0;j<3;j++)if((streams&(1u<<j))&&!mr.vbo[j])return false;
    for(unsigned j=0;j<3;j++)if(streams&(1u<<j))
        M_FN(CmdBindVertexBuffers)(cb,j,1,&buffers[j],&offsets[j]);
    M_FN(CmdBindIndexBuffer)(cb,gpu.solar.buf,48ull*gpu.fire_v,VK_INDEX_TYPE_UINT32);
    M_FN(CmdDrawIndexed)(cb,gpu.fire_i*(double_side?2:1),1,0,0,0);
    for(unsigned j=0;j<3;j++)if(streams&(1u<<j))
        M_FN(CmdBindVertexBuffers)(cb,j,1,&mr.vbo[j],&mr.vb[j]);
    M_FN(CmdBindIndexBuffer)(cb,mr.ibo,mr.ib,mr.it);
    return true;
}
#include "pose_echo40.h"
#include "field23.h"
static bool m_solar(VkCommandBuffer cb,unsigned n,long seq,mpipe p){
    unsigned streams=p.fireStreams;
    actor_draw a=base_part[m_part(n)];
    if(a.sequence!=seq || !b22_exact(a)){
        int key=b22_claim_solar(seq,n,p);
        if(!key){b22_note(B22_MISS,seq,n,p);return false;}
        b22_note(key-1,seq,n,p);
    }
    if((streams&5)!=5 || !gpu.fire_i){b22_note(B22_STREAMS,seq,n,p);return false;}
    if(n==39021){
        if(!m_cutout(cb,streams,gpu.solar.buf,40ull*gpu.fire_v,false)){
            b22_note(B22_STREAMS,seq,n,p);return false;
        }
        if(last_solar<=0 || seq-last_solar>2)b22_note(B22_SEEN,seq,n,p);
        last_solar=seq;
    }
    if(seq%30==0)LOGI("M8 solar seq=%ld part=%u indices=%u",seq,n,n==39021?gpu.fire_i:0);
    return true;
}
// The field shadow draw comes before the actor's color pass. Its own
// 93-joint pose and light matrix are already current, even while airborne.
static bool m_shadow(VkCommandBuffer cb,unsigned n,long seq){
    mpipe p;
    if(!v40_bound(&p) || !p.shadowStreams ||
       !gpu.shadow_skin || !mr.vbo[1] || !mr.vbo[2])return false;
    const float *u=m_pose_buffer(6256);
    if(!u)return false;
    if(n==5976)return true; // caller verified the stowed relic
    // Also check the scale of the actor's pelvis and the last joint in
    // each palette. Avoid consuming unrelated small scene meshes.
    unsigned first=n==3342?34:13, last=n==3342?92:34;
    for(unsigned j=first;j<=last;j+=last-first){
        const float *r=u+12*j;
        float s=r[0]*r[0]+r[1]*r[1]+r[2]*r[2];
        if(!(s>.90f && s<1.03f))return false;
    }
    if(n==3342)mirror_shadow40(seq,u);
    // The 312-index accessory shares the pelvis and world transform.
    // The cutout mesh includes both head and garment, so draw only once.
    if(n==3342 && !m_cutout(cb,p.shadowStreams,gpu.solar.buf,gpu.shadow_skin,p.shadowCull))return false;
#ifdef TRACE_ROSTER
    if(seq%60==0)LOGI("M9 shadow seq=%ld n=%u indices=%u cull=%d",seq,n,n==3342?gpu.fire_i:0,p.shadowCull);
#endif
    return true;
}
static bool m_draw(VkCommandBuffer cb,unsigned n,unsigned instances,unsigned start,int base,unsigned fi){
    if(m_intro(cb,n,true))return true;
    long seq=model_seq,target=model_target,who=target>>8,mode=target&255;
    b22_tick(seq,target,t17_transitionSlots);
    b23_tick(seq);
    c16watch(cb,seq,n);
    if(!mr.pipe||cb!=mr.cb||!mr.vbo[0]||!mr.ibo||instances!=1||base||start||fi||gpu.ready!=1)return false;
    if(b23_mid(n)){
        mpipe item;
        return b22_local(seq) && v40_bound(&item) &&
               b23_draw(cb,n,seq,item);
    }
    if(!mr.s[0]||!mr.s[1]){
        /* A solar cutout uses the existing shader and changes only geometry,
           unlike color draws that must save and restore both descriptors. */
        mpipe item;
        if(b22_part(n) && b22_local(seq) && v40_bound(&item)){
            if(b23_alt(item))return b23_draw(cb,n,seq,item);
            if(item.fireStreams)return m_solar(cb,n,seq,item);
            if(item.stride==24 && item.colors==5)b22_note(B22_UNBOUND,seq,n,item);
        }
        return false;
    }
    long originalMode=mode;
    int slots=t17_transitionSlots;
    // fp_last_arms is only stamped after rendering OUR own gloves. Also
    // recognise the native pair when Tan is active and h113 is previewed.
    static _Thread_local long b18_raw_fp;
    if(slots && (n==12024 || n==17229)){
        mpipe raw;
        if(v40_bound(&raw) &&
           raw.vs==0xa0257461 && raw.fs==0x76e5588e &&
           raw.stride==24 && raw.colors==5)b18_raw_fp=seq;
    }
    int b18_fp=seq>0 && (fp_last_arms==seq || b18_raw_fp==seq);
    if(slots){
        int b21_skin=0;
        if(n==15762 || n==16899 || n==17814 || n==39021){
            mpipe menuPart;
            b21_skin=v40_bound(&menuPart) &&
                     menuPart.vs==0x3e207b6e && menuPart.fs==0x76e5588e &&
                     menuPart.stride==24 && menuPart.colors==5 && menuPart.replacement;
        }
        int chosen=b21_choose(&b21_frame,seq,target,n,slots,b18_fp,
                              seq>0 && tr17_lastMenu==seq,b21_skin,m8_showcase||m8_talent,m8_relic);
        if(b21_skin && seq>0 && (n==15762 || n==16899 || n==17814) &&
           b21_frame.side==B21_MENU && (b21_frame.observed&B21_MENU))
            InterlockedExchange(&tr17_lastMenu,seq);
        if(chosen!=target){
            if(!chosen)return false;
            target=chosen;mode=target&255;who=target>>8;
#ifdef TRACE_ROSTER
            LOGI("Transition17 part seq=%ld n=%u from=%ld to=%ld",seq,n,originalMode,mode);
#endif
        }
    }
    bool preview=(mode==13||mode==14);
    bool playing=(mode==90&&who==113);
    if(playing && (n==12024||n==17229||n==17814))return fp_draw(cb,n,seq);
    if(!playing&&!preview)return false;
    // The stowed relic and the drawn super blade use the very same mesh.
    // Only the stowed copy is paired with Tan's separate unhelmeted head.
    static _Thread_local long stow_frame;
    bool stowed=stow_frame>0 && seq>=stow_frame && seq-stow_frame<=1;
    if(playing && (n==3342||n==312||(n==5976&&stowed)))return m_shadow(cb,n,seq);
    if(playing && n==24264 && stowed){
        mpipe relic;
        if(v40_bound(&relic) &&
           relic.vs==0x241f254f && relic.fs==0x0b1ed367 && relic.colors==5){
            if(seq%90==0) LOGI("M9 stowed relic seq=%ld",seq);
            return true;
        }
    }
    // During the reserve card's introduction the game draws a separate
    // animated face instead of the helmet. Keep both passes for Tan.
    // Haven and weapon stow animations use the same separate animated
    // face (including the ponytail) as the introduction in the roster.
    if((preview||playing) && n==28440){
        mpipe face;
        if(!v40_bound(&face))return false;
        bool facial=face.vs==0x3589d9b4 && face.fs==0x5235bc33;
        if(facial && playing)stow_frame=seq;
        bool mask=face.vs==0x252515b5 && face.fs==0xf8c24a6f;
        if(facial && seq%30==0)LOGI("M8 face variant seq=%ld preview=%ld",seq,mode);
        return facial||mask;
    }
    bool hand=n==15762,leg=n==17814,body=n==39021;
    if(!body&&!hand&&!leg&&n!=4656&&n!=17982&&n!=16899&&n!=1152)return false;
    if(playing&&!body&&n!=4656&&n!=17982)return false;
    // The scene may still submit a field body on the first menu frame.
    // tr17_for_draw above owns the choice of field versus menu skeleton.
    mpipe p;
    if(!v40_bound(&p))return false;
    if(playing && b23_alt(p))return b23_draw(cb,n,seq,p);
    if(playing && p.fireStreams){
        bool drawn=m_solar(cb,n,seq,p);
#ifdef TRACE_ROSTER
        if(n==39021 && (p.colors==5 || !drawn))
            LOGI("M9 solar opening seq=%ld attachments=%u streams=%u drawn=%d",seq,p.colors,p.fireStreams,drawn);
#endif
        return drawn;
    }
    if(p.vs==0xcf8d1b62&&preview&&p.fs==0xf8c24a6f)return true;
    if(!p.replacement||p.vs!=0x3e207b6e||p.fs!=0x76e5588e){
        if(playing && b22_part(n) && b22_local(seq) && p.stride==24 && p.colors){
            actor_draw a=base_part[m_part(n)];
            if(a.sequence==seq && b22_exact(a) && p.colors==1 &&
               p.vs==0xcf8d1b62 && p.fs==0xf8c24a6f){
                b22_note(B22_AUX,seq,n,p);
                return true;
            }
            b22_note(B22_SHAPE,seq,n,p);
        }
        return false;
    }
    // Body18: same screen pass, independent h113 pose. A missing skin
    // descriptor on a partial preview is not permission to draw Tan.
    const float *u=NULL;
    if(preview){
        if(p.colors!=5 || p.stride!=24)return false;
        static _Thread_local body18_frame b18;
        int emit=body18_menu(&b18,seq,who,mode,n,slots,b18_fp,
                             originalMode==13 || tr17_lastMenu==seq);
        if(emit==B18_PASS)return false;
        if(emit==B18_PART)return true;
#ifdef TRACE_ROSTER
        if(seq%60==0 || originalMode!=mode)
            LOGI("Body18 local preview seq=%ld n=%u owner=%ld",seq,n,who);
#endif
    }else{
        if(!body){
            /* The replacement contains both parts. Neither of these two
               batches needs its own hand / head palette for drawing. */
            if(!m_pose() && !(b22_local(seq) && p.colors==5 && p.stride==24))return false;
            b22_stash(seq,n);
            return true;
        }
        u=m_pose();
        if(u)b22_stash(seq,n);
        else if(p.colors==5 && p.stride==24 && b22_cached(seq))
            b22_note(B22_CACHED,seq,n,p);
        else {b22_note(B22_NOSKIN,seq,n,p);return false;}
    }
    unsigned slot=(gpu.slot++)%128;
    float *pose=(float*)(gpu.pose.data+slot*4096);
    bool solar=playing && last_solar>0 && seq>=last_solar && seq-last_solar<=1;
    double now19=preview && who==113 && mode==13?e19_clock():0.;
    float t18=now19?(float)fmod(now19,60.):(float)(GetTickCount64()%60000)*.001f;
    if(!preview){
        if(u){
            memcpy(pose,u+1556,28*sizeof(float));
            memcpy(pose+28,u+4,12);
            memcpy(pose+32,u+20,68*48);
            pose[31]=0.f;
            b22_pose(seq,pose);
            b23_anchor(seq,pose);
        }else memcpy(pose,b22f.body,sizeof b22f.body);
        pose[31]=(solar || (playing && eye31_mantle(who,mode)))?-1.f:0.f;
        pose[1020]=t18;
        pose[1008]=pose[1009]=pose[1010]=pose[1011]=0.f;
    }else{
        // A new overview owns one entrance. All its subpages share time.
        static _Thread_local E21Timer timer21;
        float welcome21=-1.f;
        if(now19){
            uint32_t ticket21=(uint32_t)InterlockedCompareExchange(&e21_ticket,0,0);
            double age21=e21_elapsed(&timer21,now19,ticket21);
            // Keep the unwrapped age for the one-shot, so loop boundaries
            // reproduce only the idle / reading cycle, never the entrance.
            t18=(float)fmod(age21,120.);
            if(ticket21)welcome21=(float)age21;
            else if(!m8_talent && !m8_showcase && !m8_relic && age21<1.25){
                // Observed native models arrive before the title (up to 984 ms).
                // Hold the starting stance, never advance without confirmation.
                // Unknown screens fall back to normal idle after the lead-in.
                t18=welcome21=0.f;
            }
        }
        if(!entry21_motion(pose,welcome21))body18_local_pose(pose,t18);
        if(who==113 && mode==13){
            studio20_finish(pose,t18);
#ifdef TRACE_ROSTER
            if(seq%20==0)LOGI("Crystal12 t=%.3f pos=%.3f %.3f %.3f energy=%.3f",pose[1020],pose[1008],pose[1009],pose[1010],pose[1011]);
#endif
        }
        LONG yaw=m9_orbit_enabled?InterlockedCompareExchange(&osiris_orbit_mdeg,0,0):0;

        if(who==113 && mode==13){
            static _Thread_local E19Camera e19;
            int dest=m8_talent?E19_TALENT:m8_showcase?E19_SHOW:m8_relic?E19_RELIC:E19_NORMAL;
#ifdef TRACE_ROSTER
            int moving19=e19.moving, previous19=e19.mode;
#endif
            E19View frame19=e19_update(&e19,now19,(uint32_t)e19_epoch,dest,yaw*.00001745329252f);
            orbit_pose(pose,frame19.yaw);
            e19_project(pose,frame19);
#ifdef TRACE_ROSTER
            if(previous19!=e19.mode || moving19!=e19.moving || (e19.moving && seq%4==0))
                LOGI("Ease19 seq=%ld dest=%d moving=%d zoom=%.4f y=%.4f yaw=%.3f",
                     seq,dest,e19.moving,frame19.zoom,frame19.y,frame19.yaw);
#endif
        }else{
            orbit_pose(pose,yaw*.00001745329252f);
            if(who==113 && mode==13 && !m8_showcase && !m8_talent && !m8_relic){
                // Keep the bottom of the boots in place. Include the crystal in the same projection.
                for(int k=0;k<4;k++){
                    pose[k]=.959f*pose[k]-.019f*pose[12+k];
                    pose[4+k]=.959f*pose[4+k]-.036f*pose[12+k];
                }
            }
            if(m8_showcase)pose[3]+=.352f; // centre the actor with the side panels removed
            if(m8_talent){
                for(int k=0;k<4;k++){
                    pose[k]=1.47f*pose[k]-.219f*pose[12+k];
                    pose[4+k]=1.47f*pose[4+k]-.412f*pose[12+k];
                }
            }else if(m8_relic){
                // Chest portrait beside the node tree, with the visor below the top bar.
                for(int k=0;k<4;k++){
                    pose[k]=1.82f*pose[k]-.036f*pose[12+k];
                    pose[4+k]=1.82f*pose[4+k]-.681f*pose[12+k];
                }
            }
        }
        if(seq%45==0)LOGI("M8 idle seq=%ld target=%ld yaw=%ld",seq,target,yaw);
    }
    if(playing && body && !solar)cast16_motion(pose,false,seq);
    unsigned flights=playing && who==113 && !preview && body && p.colors==5 ? w20_update(seq,pose,pose):0;
    m_emit(cb,&p,slot,flights);
    if(playing && body && !preview)echo_body40(cb,&p,seq,pose);
#ifdef TRACE_ROSTER
    static _Thread_local long tr17_lastBody,tr17_lastList;
    if(who==113){
        long *last=body?&tr17_lastBody:&tr17_lastList;
        if(*last+1!=seq || mode!=originalMode)
            LOGI("Transition17 draw seq=%ld n=%u mode=%ld gap=%ld",seq,n,mode,seq-*last);
        *last=seq;
    }
#endif
    static int lastmode;
    if(seq%90==0||mode!=lastmode){LOGI("M8 draw seq=%ld owner=%ld mode=%ld n=%u slot=%u",seq,who,mode,n,slot);lastmode=mode;}
    return true;
}
