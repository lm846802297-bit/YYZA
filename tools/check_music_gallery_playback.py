"""Headless music gallery regression; run python tools/check_music_gallery_playback.py."""

import re,textwrap
from pathlib import Path
from types import SimpleNamespace as NS
import sys
path=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'YYZA/game/systems/gallery.rpy'
s=path.read_text('utf-8-sig').splitlines()
calls=[]
def play(p,**kw):
    if p.endswith('/fail.ogg'): raise ValueError()
    calls.append((p,kw))
store=NS(music_cur=None,music_category='BGM',music_loop_mode='list')
renpy=NS(loadable=lambda p:not p.endswith('/missing.ogg'),music=NS(play=play,get_playing=lambda c:None),random=NS(choice=lambda a:a[0]),set_screen_variable=lambda *a,**kw:None,restart_interaction=lambda:None)
ns=dict(store=store,renpy=renpy,AUDIO_LEVEL={},is_music_unlocked=lambda k:k!='locked')
ns['MUSIC_CATALOG']={k:(k,'',('\u97f3\u6548' if k=='sfx' else 'BGM'),k+'.ogg') for k in ['main','missing','locked','dlc','fail','sfx']}
for name in 'music_back_to_menu music_track_path music_can_play music_is_sfx music_play_volume music_gallery_play music_eof_advance music_prev_next music_by_category'.split():
    i=next(i for i,l in enumerate(s) if l.startswith(f'    def {name}('))
    j=next(j for j in range(i+1,len(s)) if s[j].strip() and not s[j].startswith('        '))
    exec(textwrap.dedent('\n'.join(s[i:j])),ns)
pl,eof,pn=[ns[k] for k in ['music_gallery_play','music_eof_advance','music_prev_next']]
pl('main','BGM','list')
for bad in ['missing','locked','fail','no_id']:
    pl(bad,'BGM','single')
    assert len(calls)==1 and store.music_cur=='main' and store.music_loop_mode=='list'
assert pn('main','BGM',0)[1]=='dlc'
eof(); assert store.music_cur=='dlc'
pl('main','\u5168\u90e8','shuffle'); eof(); assert store.music_cur=='dlc'
pl('sfx','\u97f3\u6548','single'); n=len(calls); eof(); assert n==len(calls) and not calls[-1][1]['loop']
renpy.music.get_playing=lambda c:'busy'
pl('main','BGM','list'); n=len(calls); eof(); assert n==len(calls)
print('PASS missing/locked/decoder error, manual skip, list, shuffle, SFX and active playback')

title="audio/bgm/bgm_yyza_title.ogg"
for at_title,exists,playing,expected in (
    (True,True,'other',['stop ambience',title,'return']),
    (True,True,title,['stop ambience','return']),
    (True,False,'other',['stop ambience','op','return']),
    (False,True,'story',['return']),
):
    events=[]
    ns.update(store=NS(main_menu=at_title),config=NS(main_menu_music=title),
              stop_ambience=lambda **kw:events.append('stop ambience'),
              play_cue=lambda cue,**kw:events.append(cue),Return=lambda:'return')
    renpy.loadable=lambda path:exists
    renpy.run=events.append
    renpy.music.get_playing=lambda channel:playing
    renpy.music.play=lambda path,**kw:events.append(path)
    ns['music_back_to_menu']()
    assert events == expected, (at_title,exists,playing,events)
print('PASS title restore, no repeat, OP fallback and story context')

if __name__ == '__main__':
    sys.exit(0)
