# Putting horses into the user's game: what the "Add to game" page asks for. The work itself is in place.py
import json, os, struct, tempfile, threading, time, traceback
import place, running, share

NOW = {'say': '', 'game': None, 'games': [], 'unsaved': False}; WORK = threading.Lock()      # one thing at a time in the game files
LIB = None; SET = {'file': None, 'v': {}}; settings_put = unpack = None


def setup(lib, settings, put, un):
    global LIB, SET, settings_put, unpack
    LIB, SET, settings_put, unpack = lib, settings, put, un


# ---------- the game
def say(t): NOW['say'] = t
def games(): return [dict(path=g, label=place.label(g)) for g in NOW['games']]
def known(path):                               # games of before, those that are still there
    L = [g for g in json.loads(SET['v'].get('games') or '[]') if os.path.isdir(g) and place.is_game(g) and place.whole(g)]; return L
def known_games(): return NOW['games'] or known(0)
def remember(): settings_put({'games': json.dumps(NOW['games'][:60])})
def found(folder):
    L = place.find_games(folder)
    if not L: raise ValueError('There is no Star Stable in this folder. Choose the folder of the game itself: the one that has "Data" or "PackFiles" in it, or a folder above it.')
    L = [g for g in L if place.whole(g)]
    if not L: raise ValueError('This folder has only a few files of a game in it, like an add-on or a backup. Choose the folder of the game itself: its "Data" folder has many thousands of files.')
    NOW['games'] += [g for g in L if g not in NOW['games']]; remember(); return L
def open_game(path):
    if path not in NOW['games']: raise ValueError('Choose the folder of this game first.')
    with WORK:
        try: g = place.Place(path, LIB, say); n = g.repair(); i = dict(g.info(), repaired=n); NOW['game'] = g; settings_put({'game': path}); return i
        except (OSError, struct.error, StopIteration, KeyError, IndexError, UnicodeDecodeError) as e: trouble(e); raise ValueError('This game could not be read. Its files may be damaged, or it is a version this app does not know yet.\n(%s)' % (str(e) or type(e).__name__))
        finally: say('')
def game():
    if not NOW['game']: raise ValueError('Choose your game first.')
    return NOW['game']
def trouble(e):
    if SET['file']:
        with open(os.path.join(os.path.dirname(SET['file']), 'problems.txt'), 'a', encoding='utf8') as f: f.write(time.strftime('%Y-%m-%d %H:%M:%S\n') + traceback.format_exc() + '\n')


def act(what, q, b):
    """what the page asks for -> an answer for it"""
    if what == 'state': NOW['games'] = NOW['games'] or known(0); return dict(games=games(), last=SET['v'].get('game') if SET['v'].get('game') in NOW['games'] else None)
    if what == 'browse':
        from window import ask_path
        p = ask_path(True, title='Choose the folder of your game'); return dict(found=[dict(path=g, label=place.label(g)) for g in found(p)] if p else None, games=games())
    if what == 'find': return dict(found=[dict(path=g, label=place.label(g)) for g in found(q['path'])], games=games())
    if what == 'forget': NOW['games'] = [g for g in NOW['games'] if g != q['path']]; remember(); return dict(games=games())
    if what == 'open': return open_game(q['path'])
    g = game()
    if what == 'running': return dict(running=bool(running.pid(g.client)), waiting=g.waiting)
    with WORK:
        try:
            if what == 'add': F = dict(unpack(b)); n = g.add(json.loads(F.pop('horse')), F); return dict(n=n, placed=g.list(), sale=g.next_sale(), breeds=g.game.breed_list(), mine=g.load(n).get('sale'))
            if what == 'details': return g.details(int(q['n']))
            if what == 'edit': F = dict(unpack(b)); w = g.edit(int(q['n']), json.loads(F.pop('horse')), F); return dict(placed=g.list(), sale=g.next_sale(), breeds=g.game.breed_list(), written=w)
            if what == 'put': r = g.put(int(q['n'])); return dict(r, placed=g.list())
            if what == 'quests': return dict(quests=g.quests())
            if what == 'market': return g.markets(int(q.get('n') or 0) or None)
            if what == 'sell': w = g.sell(int(q['n']), json.loads(bytes(b))); return dict(placed=g.list(), written=w)
            if what == 'erase': n = g.erase([int(n) for n in q['n'].split(',') if n], q.get('every') == '1'); return dict(placed=g.list(), kept=g.kept(), sale=g.next_sale(), written=True, taken=n)
            if what == 'mend': return dict(taken=g.mend())
            if what == 'remove': w = g.remove([int(n) for n in q['n'].split(',')], q.get('files') == '1', int(q.get('release') or 0) or None); return dict(placed=g.list(), kept=g.kept(), sale=g.next_sale(), written=w)
            if what == 'world': return g.around()
            if what == 'shared': return share.state(g)
            if what == 'friends':              # a file from a friend: first only what is in it, then (go) into the game
                t = os.path.join(tempfile.gettempdir(), 'create_a_horse_%d.friends' % os.getpid())
                if b:
                    with open(t, 'wb') as f: f.write(b)
                if q.get('go') != '1': return share.look(g, t)
                n = share.take(g, t); os.remove(t); return dict(placed=g.list(), kept=g.kept(), sale=g.next_sale(), breeds=g.game.breed_list(), taken=n)
            if what == 'clear': w = g.clear(json.loads(bytes(b)), q.get('files') == '1', int(q.get('release') or 0) or None); return dict(g.around(), written=w)
            if what == 'wipe': n = g.wipe(json.loads(bytes(b)), q.get('every') == '1'); return dict(g.around(), written=True, taken=n)
            if what == 'everywhere': w = g.everywhere(int(q['n'])); return dict(placed=g.list(), written=w)
            if what == 'back': w = g.bring_back(); return dict(g.around(), written=w)
            if what == 'undo': g.undo(); return dict(placed=g.list(), sale=g.next_sale())
        except PermissionError: raise ValueError('The game files are in use. Close the game (and its server window), then try again.')
        except OSError as e: trouble(e); raise ValueError('The game files could not be written: %s' % (e.strerror or e))
        finally: say('')
    raise KeyError(what)


def give(path):                                # all horses of the game that is open into a file for friends
    g = game()
    with WORK:
        say('Packing the horses')
        try: return share.save(g, path)
        finally: say('')


def asked():                                   # before closing: is something not finished?
    g = NOW['game']
    if WORK.locked(): return 'The game files are being written right now. Closing the app would break that off.\n\nClose it anyway?'
    if g and g.waiting: return 'Your horse is written into the game files when the game closes. If you close this app now, that does not happen, and you have to press Place again.\n\nClose the app anyway?'
    if NOW['unsaved']: return 'Your horse is not in the game yet.\n\nClose the app anyway?'
