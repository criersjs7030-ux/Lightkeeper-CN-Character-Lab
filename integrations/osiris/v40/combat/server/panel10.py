"""Two native roster rows with owned gear and no trial projection."""
import time
import growth
from tan_flow import OUT,record
A,B="h104","h113"

def marker(s):
    growth.publish_levels(s)
    dest=OUT/'portrait.owner'
    tmp=dest.with_suffix('.change')
    tmp.write_bytes({A:b'h104', B:b'h113'}.get(s.characters.role,b'h1040'))
    growth.replace_display(tmp,dest)
    preview(s.characters.role)


def preview(role):
    dest=OUT/'portrait.preview'
    tmp=dest.with_suffix('.pending')
    tmp.write_bytes({A:b'h104', B:b'h113'}.get(role,b'h1040'))
    growth.replace_display(tmp,dest)

def login(s,p):
    cards = p["Role_roleData"]
    cards.pop("t104",None)
    p.pop("Role_tempRole",None)
    for role in (A,B):
        assert cards[role]["roleId"] == role
        assert cards[role]["reliquaryData"]["reliquaryID"] == int(role[1:])
        cards[role]["isNew"]=True
    s.profile_cards=frozenset(cards)
    p["Role_starRoleList"]=visible_stars(s)
    p["Role_roleID"]=s.characters.role
    s.tan_last_switch=0.
    import body16_display
    body16_display.publish(s.characters.role)
    import cn113
    cn113.orb_look(s,login=True)
    marker(s)
    record(s,"login",trial=False,inRoster=True,stars=p["Role_starRoleList"][:],
           publicRole=p["Role_roleID"],cards={r:cards[r]["reliquaryData"]["reliquaryID"] for r in (A,B)},
           before=growth.state(s))

def visible_stars(s):
    return [r for r in s.avatar.get("stars",[]) if r in s.profile_cards]

def select(s,role):
    old=s.characters.role
    if not s.settled or role==old or role not in s.profile_cards or role not in s.characters.equips:return
    s.tan_last_switch=time.monotonic()
    s.characters.take(role)
    # TeamBtnInCombatMainUI reads the fireteam record, separately from Role_roleID.
    if s.characters.role==role:
        me=s.avatar_id
        s.set_attr(me,["Team_teamData","teamMemberDict",me.decode(),"roleID"],role)
        import portrait36
        portrait36.team(s,role)
        s.log("V16 fireteam portrait follows "+role)
    marker(s)
    record(s,"profile",source="native",previous=old,selected=s.characters.role,after=growth.state(s))
