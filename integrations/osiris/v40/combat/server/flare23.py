"""V23 solo cosmetic preset. Never edit shared BaseModel dictionaries or saves."""
LEGACY='e104a1_pro'
DRAGON='e108a2_emit'
OWNER='h113'
FIELDS=('modelFile','fpsModelFile')

def look(models,active):
    """The physical spell keeps its key and its own rotation and hit settings.
    Only use the friendly Q asset, including for first-person play. The data
    source has a separate enemy PvP appearance that is intentionally unused.
    """
    original=models[LEGACY]
    if original.get('charID')!=LEGACY or original.get('resourceType')!=1:
        raise ValueError("unrecognized native orb")
    paths={}
    source=models[DRAGON] if active else original
    if active and (source.get('charID')!=DRAGON or source.get('resourceType')!=1):
        raise ValueError('missing dragon Q')
    for field in FIELDS:
        raw=source.get(field) or (source.get('modelFile') if active else None)
        if not isinstance(raw,list) or len(raw)!=1 or not isinstance(raw[0],str):
            raise ValueError("unexpected native effect path")
        expected=('108/108_wl_solar_a2_emit01' if active else '104/104_wl_solar_a1_emit_r')
        if raw[0]!='Effect/Effect_subclass/warlocks/solar/'+expected:
            raise ValueError('review local asset revision')
        paths[field]=list(raw)
    return {'BaseModel':[(LEGACY,LEGACY,paths)]}

def sync(session,models,publish,*,login=False):
    """Only active role changes and login select this solo preset.
    While this solo preset is in use every local use of LEGACY shares its skin.
    Resend at login because a reconnected client can retain a previous skin.
    """
    active=session.characters.role==OWNER
    if not login and getattr(session,'_orb23_active',None) is active:
        return
    # Verify a clean restoration is possible even before applying the skin.
    baseline=look(models,False)
    rows=baseline
    if active:
        try:rows=look(models,True)
        except (KeyError,ValueError):
            session.log('V23 QV native appearance retained, review dragon Q assets')
            active=False
    publish(session,rows)
    session._orb23_active=active
    session.log('V23 QV appearance requested '+(DRAGON if active else LEGACY)+' role='+session.characters.role)
