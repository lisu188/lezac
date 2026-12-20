"""Original 16-bit Level 2 weapon switching, overlapping bombs and reentry.

Five routes also check original DOSBox actor and damage storage at presentation
and post-update. Reference and limits: docs/recovery/level2_weapon_phases.md.
"""
from level2_pair_replay import require, run_suite


def events(*steps):
    return b''.join(f'event {tick} {action} {key}\n'.encode('ascii')
                    for tick, action, keys in steps for key in keys.split())


def chord(*release):
    return 932, events((742, 'down', 'x z right left'), *release)


def jump_chord(horizontal):
    return 932, events((742, 'down', horizontal), (742, 'down', 'm c up down'),
                       (744, 'up', 'm c up down'), (747, 'up', horizontal))


def blast(stop, fire):
    approach = events((742, 'down', 'x'), (744, 'down', 'right'), (stop, 'up', 'right'),
                      (840, 'up', 'x'), (849, 'down', 'x z'), (855, 'up', 'x z'))
    if fire == 872:
        launch = events((872, 'down', 'n insert'), (873, 'up', 'n insert'),
                        (873, 'down', 'z'), (895, 'up', 'z'))
    else:
        launch = events((872, 'down', 'n'), (873, 'up', 'n'), (873, 'down', 'z'),
                        (fire, 'down', 'insert'), (fire+1, 'up', 'insert'),
                        (fire+1, 'down', 'left'), (895, 'up', 'z'), (918, 'up', 'left'))
    return 1002, approach + launch + events((926, 'down', 'x'), (938, 'down', 'right'))


def reentry():
    # The last volley kills both players. Release P1 while inactive and
    # keep P2 holding through reentry, then release during its active turn.
    volley = b''.join(events((t, 'down', 'n'), (t+1, 'up', 'n')) for t in range(742, 1010, 6))
    return 1140, volley + events((1009, 'down', 'x z left right'), (1040, 'up', 'x z'),
                                 (1080, 'down', 'n'), (1081, 'up', 'n'),
                                 (1088, 'down', 'insert'), (1089, 'up', 'insert'),
                                 (1092, 'up', 'left right'))


ROUTES = {
    'switch-4-5': chord((746, 'up', 'x z'), (747, 'up', 'left right'),
                        (747, 'down', 'insert'), (748, 'up', 'insert')),
    'switch-5-4': chord((746, 'up', 'left right'), (747, 'up', 'x z'),
                        (747, 'down', 'n'), (748, 'up', 'n')),
    'switch-5-5': chord((747, 'up', 'left right x z'), (747, 'down', 'n insert'),
                        (748, 'up', 'n insert')),
    'switch-hold': chord((745, 'down', 'insert'), (746, 'up', 'insert'),
                         (747, 'down', 'n'), (748, 'up', 'n'),
                         (750, 'up', 'x z'), (752, 'up', 'left right')),
    'burst-center': blast(834, 892),
    'burst-offset': blast(830, 892),
    'burst-late': blast(834, 894),
    'dual-key': blast(812, 872),
    'switch-reentry': reentry(),
    'jump-chord-both': jump_chord('x z left right'),
    'jump-chord-first': jump_chord('x z'),
    'jump-chord-second': jump_chord('left right'),
    'jump-chord-none': jump_chord(''),
}

EXPECTED = {
    'jump-chord-both': {
        'route': '7ac12a96351530c92dc6349052e469d0e4a399bf4eb198983cd6e8debf184cf4',
        'rgb': 'c7daaadd4ff38f6d7eefab17ee4111a698dde5cf57aea966413f104ef276ba50',
        'actors': 'be80d2093e664543c8bbb4e9e824daa985bb1eb671ed0157f7427164df242640',
        'terrain': '6a91d8d98fd9133eddf8a9289e386426aaf84274feb488fd00738e7fb33826ca',
        'states': '1ea0e0c719720c712095c3fb800adb7022713e196a246f8b6afb6f42894a7f55',
        'live': '3c1177fc172440aff61799742cd86dd7daf104b250d1e72dd29353bc699a7e00',
        'weapons': 'ed475991e3a564f61a25df1c173bfd0db3f1ceee2969c415593ca3917ac1ee56',
        'flames': '4aa4984dfea2095d46a4a8e2fa7d3134e1947d6f4c9ed8b6d8c8c8ef890223ff',
    },
    'jump-chord-first': {
        'route': 'a873f22a89e9d5c974b48c7763fb7c58335e2caddb4d32f09ebaafed9141955a',
        'rgb': 'e6b6efd0ff110d37bd13c2eccdea3e433b031b728d4c4ef77f31e4d02589e965',
        'actors': '562d1f417119df651d6f91de57c1544e80ec3ac7811813747c3f176a79013cad',
        'terrain': '6a91d8d98fd9133eddf8a9289e386426aaf84274feb488fd00738e7fb33826ca',
        'states': '1ea0e0c719720c712095c3fb800adb7022713e196a246f8b6afb6f42894a7f55',
        'live': '3c1177fc172440aff61799742cd86dd7daf104b250d1e72dd29353bc699a7e00',
        'weapons': '38d2a64ada083177a2bbbaf6b360602f05755ed7cfa8909ae9524ac5d0e707f3',
        'flames': '4aa4984dfea2095d46a4a8e2fa7d3134e1947d6f4c9ed8b6d8c8c8ef890223ff',
    },
    'jump-chord-second': {
        'route': 'bab8e5afcb6e0f43f92cca04f00473cd9705efcc50cd9f7abf3092391048f96f',
        'rgb': '17c3c4f9c30ec49853c17b531274f2728c68c3605350c4f902d453d2b9535a21',
        'actors': '0d1f90b6e9d1971acbb3ce1354f1fb173d543822a4408fb6edb4c21c98fa4dbc',
        'terrain': '6a91d8d98fd9133eddf8a9289e386426aaf84274feb488fd00738e7fb33826ca',
        'states': '1ea0e0c719720c712095c3fb800adb7022713e196a246f8b6afb6f42894a7f55',
        'live': '3c1177fc172440aff61799742cd86dd7daf104b250d1e72dd29353bc699a7e00',
        'weapons': '8162c8d83858be6de0323033c650324cc58f66a08ad89a1b1089c25c3d8b1f79',
        'flames': '4aa4984dfea2095d46a4a8e2fa7d3134e1947d6f4c9ed8b6d8c8c8ef890223ff',
    },
    'jump-chord-none': {
        'route': '1a2d3f615193b0ccfff4de998453ca389588abfe0a1c36225d3c19ccdea80d6c',
        'rgb': 'b32ed11929b6a8d1849a3fae66fa8524680ace50eb5743b6b2fd40d41bc04f97',
        'actors': '78f73f7b70f5c2a519b2907d2ba04e32e42500ecedc97082a326f6eb433e05ee',
        'terrain': '6a91d8d98fd9133eddf8a9289e386426aaf84274feb488fd00738e7fb33826ca',
        'states': '1ea0e0c719720c712095c3fb800adb7022713e196a246f8b6afb6f42894a7f55',
        'live': '3c1177fc172440aff61799742cd86dd7daf104b250d1e72dd29353bc699a7e00',
        'weapons': 'b1d288d32064d53bf1c44905433239ba2e5ea86b7c680129793aceb572a75a58',
        'flames': '4aa4984dfea2095d46a4a8e2fa7d3134e1947d6f4c9ed8b6d8c8c8ef890223ff',
    },
    'switch-4-5': {
        'route': '9aa852b45f7b23b8c8f7f536ad330ea335d8c97e4867d922e3dc8f779926ddd2',
        'rgb': 'c690506e6f5988f07f927dba95d49d98e1a3cd007df9e816cfff5e64ac6c5728',
        'actors': 'ad647c08b34fed3d43584c5d4483d09c9c15adf6f8e1e3506593078513774a03',
        'terrain': 'd3a8e0b9e8dd7318faf3843ec313c2af6c77353b2b0669530d75a24b218da43c',
        'states': 'addaf92e68ba9b75140c4a6a9e4e9959ee0d788acb40cd847d0a84c5539a856c',
        'live': '3c1177fc172440aff61799742cd86dd7daf104b250d1e72dd29353bc699a7e00',
        'weapons': 'd2d6ac95694d17e4296eb6314690ba43cbb50f68d9d4a05dab61fbfcf83cc24b',
        'flames': 'dbca308e560c63d2d2a8f979930007fc622e78a2e635b73621cf9dcc1b954547',
    },
    'switch-5-4': {
        'route': 'd341e93f07041a5b280440dd4e61d89223f3852d83f23a96f93359070b50464f',
        'rgb': '14ec33079ce76619f2691bf42ab1b178a8a75d2600bb907a37fa48899da46a40',
        'actors': '280b1b93252c3ea437224d7b7e097e9d35ac51019fdc92ac0150ac400db2e720',
        'terrain': 'ba062089b241f0c0c936b4bcc8c8ba39604f97f16e86c8dec67318bf5e5a5452',
        'states': 'd0f4db87b24de8ba4e1bd4dda61bef1bb00c0459ee22db456006ddd35313fa54',
        'live': '1bfdcfb866f872906fa8733559257f5b0b9fd189bb938f437bcfb5682d3775e8',
        'weapons': '4f109b89e4ce338a9437b087b30215b0d2ad2fe6e0a388fd014faba295fdb7fc',
        'flames': '0650075254c850651bb13d8de86778bc7a5b6fa3c22bf77c91dea28ffa85a70b',
    },
    'switch-5-5': {
        'route': 'aae935d59b734c0813e062a063458b270acebacd9f71d7191a3eee6204ddd24b',
        'rgb': '1509cfe101d2551467ac6fb06c3e95e26a0de5395c8ce675dc6ef0a8db81eaf2',
        'actors': 'fdf2114b4f8e51c7a6f1150d642d4f5803517d280207135bba1485ad3960f0b1',
        'terrain': 'ba062089b241f0c0c936b4bcc8c8ba39604f97f16e86c8dec67318bf5e5a5452',
        'states': 'd0f4db87b24de8ba4e1bd4dda61bef1bb00c0459ee22db456006ddd35313fa54',
        'live': '1bfdcfb866f872906fa8733559257f5b0b9fd189bb938f437bcfb5682d3775e8',
        'weapons': '36ea53745b7b8e49313e2c8a1dbb9d37c2f61adc86a3fd143280d4d627cf829f',
        'flames': '0650075254c850651bb13d8de86778bc7a5b6fa3c22bf77c91dea28ffa85a70b',
    },
    'switch-hold': {
        'route': 'f8a4bf3ed914fc0dffa923916f13184f695a41164e349fd2490254778c47532a',
        'rgb': 'bec541769662cc9f0e1ae3117f94d88364844f4062594682b0d16302f8701b3c',
        'actors': 'b54ae7543011aa28b885adb9ce2ee4ae4c4e1e17a82f8d63fad8502f12f8d143',
        'terrain': '2e9e52435656f85a8acc2937902dd4a60e1f8e0950aeed0fe2775ec03c7e9292',
        'states': '1eb4d2be5ea8abe6813481b6792859199c8dd4ff979c4f71b6e52c36e659fc40',
        'live': '7be3416dda223ffa888191866e02a3186ecfe94cc1bbe251cb644db117bf6639',
        'weapons': '34c10fdf2892543c74e689ed7ee64c7f81125a8b2ce2199386cc6b9c4767a586',
        'flames': '1f54533158dfec82ab5408f202142d2bcda9e74bca1eb73bb77e5120d49c0d4a',
    },
    'burst-center': {
        'route': '33ac1f0c93fbde96bc95bce8ff10fd5c34c93a00a88b2229d2bd19133789cf22',
        'rgb': '242bcba814feae586b7be7571d4c0616963f867a6a9c932bbdb9775d691ea7e0',
        'damage': '1cf1c049c2d04695ec1ca1841510d1614e1c207f3ff142b79e9101101a76b249',
        'boundary_actors': '211422e617c9b50cf5a68acdcbc7c8f6686e6420b47ffd8e8a0ee76206a65c76',
        'actors': 'c735837d2aeb4d03a155cbe9c60d6f915d81a0bf76f4a2d8aa936be38bd6ad77',
        'terrain': 'e75d8ebf2f305018421f56b40d00f002308bd66a7abe289d14fb2f829d850f28',
        'states': '5c938aa0ec4328a1e54b31f5cc3e3f448aa477f4531bcf3298dd05735e950223',
        'live': '5f91785cc53d55ae3bb506e0ff3d43337c64c89a6f9d18c667a273458dca1057',
        'weapons': 'b661a94cccd4442aeb2bfa36a7b2c224a7910142b384d9815cc8318a9c283a3b',
        'flames': 'c515b53fe128017b5ec24d4782aac8a4239467222a984e9e3d85103485fe6d2b',
    },
    'burst-offset': {
        'route': 'e44ab2ed81a4b9edce0cc8d3fe58fbafe10b105a1eb442acbf88e4f51bfc3ba9',
        'rgb': 'b2aa4ca9416ef76c1b87c2c6ad6cea48ee09b3b87cf95317fd59adac854f7429',
        'damage': '44365dc9385f5c1226e2fb2fe176ff1e275fadd546eeb0978aebe2083d86add0',
        'boundary_actors': '50c29e1d572fb1336c64597587439d8ac5a4c7f306583011990221bd6ce61802',
        'actors': 'b4d0b94a31d959a5466be7a7f416f8579cd760d2fdda2fc063f89e088d5ea827',
        'terrain': '92d4c0adcc51d506d62b84a6524c8cd3350603e7de441dbfd5ca02fa1c70ec9d',
        'states': '0908c9089d0d7236041a73b2f5af713cc397e3230f6dc0c035f312a972574167',
        'live': 'c72a79b1f2e0bec7359dc98a7245294ae225ce5c7d863808c1080175dad67208',
        'weapons': 'b661a94cccd4442aeb2bfa36a7b2c224a7910142b384d9815cc8318a9c283a3b',
        'flames': '7ed4fadfc7b86804eacf9ef441247adbe020a5108375a031513bed35d7074171',
    },
    'burst-late': {
        'route': 'd9908d40e2dc19a750154099fc3246af1af1eca3233bc821b584b87fc1724c79',
        'rgb': 'ae9849f327b8bcc0acf23c2426ed29fbfe8a4605839335c36d24bcca6e42fc2d',
        'damage': '6b7d44f0f2f565f088a3378677df23840a9607db3269035d4684e276aa79009a',
        'boundary_actors': '9d5099ce01d865a9b0ddbedfaa44c8f9e9d82dc3e62caf05287894b6fee48806',
        'actors': '0f95af2bf517bbdad1ac7db0860c74a44d769fc0e0039dc4942f6144631756ce',
        'terrain': '65d461aac81689ce6f40b1bbdd3c24fa682790c1fc96f988c8693cf906c707ba',
        'states': 'bb34152af87f323b7aadd08a7f67021d97c2daa8e5c02fffef7eee9574c5faf8',
        'live': '1c556d01d84ea08719f2c34b43aed6a0c32f1b68274b74c194ada4a0251b89c3',
        'weapons': '284eba29b5f9779d2101e4aef4ea40895c10725c28fe00691ca138c418483592',
        'flames': '31fe4633e382b37709d07565f498487c66d34312f9710632ff392d7cdeb723a2',
    },
    'dual-key': {
        'route': '2057e19fe15a8bc1e8d6249167ef6dcfe30dab3af6e7b082c900e98efd97f71c',
        'rgb': '12b9debdceb0e8ea25946d23c9ecdd491585eb0a2c454fe4ca152f8bcb6ca7ab',
        'damage': 'ef08d0ddb1f3ffb4217605fdc2545106b9741a6dc22d6d9c03ef4d84dac6ae16',
        'boundary_actors': '294ff88b43d8ee951e83be2cdcd8350c18041f726efbdca550e0bb3ae7b2b717',
        'actors': '40b5fa7637633edca04867f8eea74d2aaf2b6dbf7cdf74effa0eb5a1dac2a253',
        'terrain': '835f9f509a151ec6f67e30a6925e6ba52737ee60f45711feb4c7c6ab8248ad6a',
        'states': 'c5bea9c900f9d09840f10e604b16e49d0f3848157348f91573a4da289b3c7581',
        'live': '66c169446a6007470be14a73df413c1ec8040c72adfde2f624ddf85ca067d21f',
        'weapons': 'd7d384868ff05f156f198e1b7d43f450f47e6d533b66d50121cc3a768eb76983',
        'flames': 'c16e9047b547da024cabc02ff81d00caf4a8c11202ba39f3da05cffe39ccb060',
    },
    'switch-reentry': {
        'route': 'a22504d880d3495d34dc6da2a1b3ac644c6e6e9e4a648bc3d72ffb7336dd1c4d',
        'rgb': '288dbb2b921240648a08f6c520df24c8598239706ffc693af932ba13ede965e0',
        'damage': '57ce6ea559ddcfd5866a33a7f406f7e0d676532cb989918c2a0c5b5e2afa9cf7',
        'boundary_actors': 'ca0dba39cefbf32b3ec67a8dff38f49503b255e6e2d18d0c10ffb9b94e5c39f2',
        'actors': 'a63fdce5895eb3d0ed2e5650f5c47b68616761d91027ea903425aa3375059618',
        'terrain': 'a339af266b0a8b418d815a263aeca2e198e9773fabd641940695e0376ca60fe8',
        'states': '0f2d69dadbd93f33965f9cdc9b98c7984d49fd1ee495d1e5aa8513c7802bb335',
        'live': '344d1cebe6e89e9cc9eca9a4b2d736a17e24b126be5e751a6f032ead784b80f1',
        'weapons': '0a9b192cd0720259bd1296c5392543e49c617b0359919b09969adf2f3bb05e14',
        'flames': 'f72f60d416c625a27e64cc45cf0666c809c9722378d481b2edcb21e9bf96631f',
    },
}

RECORDINGS = frozenset({'burst-center', 'burst-offset', 'burst-late', 'dual-key', 'switch-reentry'})

JUMP_VELOCITIES = {
    'jump-chord-both': (-848, -848),
    'jump-chord-first': (-848, 0),
    'jump-chord-second': (0, -848),
    'jump-chord-none': (0, 0),
}
# Selected types, medium ammunition remaining, then (owner, type, fuse).
RELEASE = {
    'switch-4-5': ((0, 1), (20, 18), [(2, 1, 60)]),
    'switch-5-4': ((1, 0), (19, 19), [(1, 1, 60)]),
    'switch-5-5': ((1, 1), (19, 19), [(1, 1, 60)]),
    'switch-hold': ((0, 0), (20, 19), [(2, 0, 38), (1, 0, 40)]),
}
REENTRY = {
    # Tick: ((P1 hold, P2 hold), (P1 selection, P2 selection)).
    1014: ((5, 5), (0, 0)),
    1041: ((5, 5), (0, 0)),
    1074: ((5, 5), (0, 0)),
    1081: ((0, 5), (1, 0)),
    1089: ((0, 6), (1, 0)),
    1093: ((0, 0), (1, 1)),
}


def observe(name, tick, phase, state, _raw):
    where = f'{name} {tick} {phase}'
    players = state['players']
    holds = tuple(p['cooldowns'][2] for p in players)
    if name in RELEASE and tick == 743:
        require(holds == ((1, 1) if phase == 'post_update' else (0, 0)), where + ': early or missing hold')
    if name == 'burst-center' and tick == 972:
        # DS:78C4/78C6/78C8 and the two little-endian words at (60,47) and (61,47).
        progress = state['progress']
        counters = (progress[6], progress[4], progress[1])
        cells = state['words_hex'][4 * 4760:4 * 4762]
        if phase == 'post_update':
            require(counters == (0x4020, 393, 2) and cells == '1ec01fc0', where + ': fragment allocation differs')
        else:
            require(counters == (0x401e, 393, 0) and cells == '16801680', where + ': premature fragment allocation')
    if phase != 'post_update':
        return
    if tick == 743 and name in JUMP_VELOCITIES:
        require(tuple(p['vy8'] for p in players) == JUMP_VELOCITIES[name],
                where + ': wrong vertical cancellation during weapon chord')
    selected = tuple(p['inventory'][4] for p in players)
    bombs = [(b['owner'], b['type'], b['fuse'][0]) for b in state['bombs']]
    if name in RELEASE and tick == 748:
        medium = tuple(p['inventory'][1] for p in players)
        require((selected, medium, bombs) == RELEASE[name], where + ': release and fire differ')
    if name == 'switch-reentry' and tick in REENTRY:
        require((holds, selected) == REENTRY[tick], where + ': inactive counter or reentry differs')
    if name == 'dual-key' and tick == 873:
        require(bombs == [(1, 1, 59)], where + ': expected only P1 to fire')
    if name.startswith('burst-') and tick == 932:
        late = name == 'burst-late'
        require(bombs == ([(2, 0, 2)] if late else []) and len(state['flames']) == (12 if late else 20),
                where + ': first expiry differs')
    if name == 'burst-late' and tick == 934:
        require(not bombs and len(state['flames']) == 20, where + ': second expiry differs')


if __name__ == '__main__':
    require({name for name, hashes in EXPECTED.items() if 'damage' in hashes} == RECORDINGS,
            'wrong set of two-player blast recordings')
    run_suite(__doc__, 'level2_weapon_phases', EXPECTED, ROUTES, observe)
