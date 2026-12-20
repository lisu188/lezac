"""Level 2: both players wait until the final restart decision."""

from level2_flyer_defeat import tap
from level2_pair_replay import require, run_suite
from level2_reentry import PAIR, check_countdowns, tables
from level2_weapon_phases import events

ROUTES = {
    'last-first': (1600, PAIR + tap(1552, 'n')),
    'last-second': (1600, PAIR + tap(1552, 'insert')),
    'last-both': (1600, PAIR + events((1552, 'down', 'n'), (1552, 'down', 'insert'),
                                     (1553, 'up', 'n'), (1553, 'up', 'insert'))),
    'last-wait': (1553, PAIR),
}
# Latches at 7A57 and the first active prepass for each player. Both key
# bytes are consumed on the first successful return, not one per player.
OUTCOMES = {
    'last-first': ([1, 0], (1553, None)),
    'last-second': ([0, 1], (None, 1553)),
    'last-both': ([1, 1], (1553, None)),
    'last-wait': ([0, 0], (None, None)),
}

EXPECTED = {
    'last-first': {
        'route': 'c2afd1fe1e8f19d4e7010dfd281d656a1274b138e3fb55fa9d7e7d91f87aca6f',
        'rgb': '47970d17e627dd176adf476cc6069560428b97d9dfab5ca006328f455a81b32a',
        'actors': '4f325ae89f4b675fc78015a7d42c1f7f3c47ac20bfb90f411642512e6b4a72cf',
        'terrain': 'c141e1626fb44e486f3b9c7224d372e5069e2cc488a488da80e6299580026851',
        'states': '9a12ffcc75fec62f315061a019b101757c4de678401287e25af406a68518674a',
        'live': '50308d0668b05de9877fed37dffb54e9f9f2e1445fd886ca21fbcb90be904af4',
        'weapons': 'c39555a13917602e8c145647ba524562c291856399dac3d4b9327b2d2dc8b204',
        'flames': '14fda3053923dd01adad6030d7d78f6cb08087d6daf181aa73ee57e268d6f91f',
        'damage': 'faab8dcd9872e1e618aff0fea1a1fd931e058546827242333ca3d719af6076a8',
        'boundary_actors': '49bb2a1348a0060c3280bac2fd16235b38c9fb70f54e2a9f1abf4f6bf0778fd4',
    },
    'last-second': {
        'route': '45bdf3266542e3fc6c79fb628d9d3de527d250347f0e8624f818ab4557afcbe6',
        'rgb': '0593905090651783d6e71e8d5bf143759e41cc831ec09fc57d25a9e630609fd0',
        'actors': '88a78720d60e6c88ddfdacb12f8070f8bd2fa320e823bb386e7b9645520841a4',
        'terrain': 'c141e1626fb44e486f3b9c7224d372e5069e2cc488a488da80e6299580026851',
        'states': '9a12ffcc75fec62f315061a019b101757c4de678401287e25af406a68518674a',
        'live': 'ca08bd5f6af2d37866f71ede4a5fb0ae80a2e6266ebcbef40e07af0b17afd2ca',
        'weapons': 'c101434f69dc1c64b7bdbeb6e64a2c60759811b09e18a520042b20d0779a02b6',
        'flames': '14fda3053923dd01adad6030d7d78f6cb08087d6daf181aa73ee57e268d6f91f',
        'damage': 'faab8dcd9872e1e618aff0fea1a1fd931e058546827242333ca3d719af6076a8',
        'boundary_actors': 'd30bc0732939ad2d5b7fee1e87c8902c64a043313556d6bf53110108abbcd0a3',
    },
    'last-both': {
        'route': 'e6e247e911c069cf2ef821bf0872cd5a1b6f7f23973231da6489147718070741',
        'rgb': '47970d17e627dd176adf476cc6069560428b97d9dfab5ca006328f455a81b32a',
        'actors': '4f325ae89f4b675fc78015a7d42c1f7f3c47ac20bfb90f411642512e6b4a72cf',
        'terrain': 'c141e1626fb44e486f3b9c7224d372e5069e2cc488a488da80e6299580026851',
        'states': '9a12ffcc75fec62f315061a019b101757c4de678401287e25af406a68518674a',
        'live': '1aa9c1b5d8ae796084be589a0128105b814b1856bf57db7e8b233c9785cffe66',
        'weapons': 'eecffea6ae630397994f316fdc51baee67d753e1d226343088e6bbbc6e566802',
        'flames': '14fda3053923dd01adad6030d7d78f6cb08087d6daf181aa73ee57e268d6f91f',
        'damage': 'faab8dcd9872e1e618aff0fea1a1fd931e058546827242333ca3d719af6076a8',
        'boundary_actors': '49bb2a1348a0060c3280bac2fd16235b38c9fb70f54e2a9f1abf4f6bf0778fd4',
    },
    'last-wait': {
        'route': '3aed05e5b72ed4f990d47b4c7f495b8229b6599a667668b5f51d0c46dd75a1ff',
        'rgb': '30d34196046b4fde1240bc1c2d53687a28a42cde9af295c9e956fe9a6953e64e',
        'actors': '70245e7df6073a1d5b0607f81db16e67c016500b2210bacd4e696fb947066ad1',
        'terrain': '51ca1ebb970c36380b3591008fb584dcf44f38feddce05c1f895571d19e0af89',
        'states': '94bd34c8f0bc3ae28236dd996f26b2c001e8510059467990e41f15ca8a471836',
        'live': 'c584b0bd577f14d0c93c31718fc6bb058cc0ae041f874c6cb051e89572ee7ec7',
        'weapons': 'e22438bef25154ff06332d1a54d1aca5fa5d9ee56e91bb724512832f2ea3f4f7',
        'flames': '54333d933e303d40d6a0a9b9c2fe9374b6691486c6ef44b4627a819657338d3d',
        'damage': 'd5caaa668256f612a93d470e77026be26dd7c56c990a3833b56bd7d2e1e61014',
        'boundary_actors': '8de47734498c693f36d4e571ddd4c5d5328d6db42ceb685ec132f10e850dfe03',
    },
}


def observe(name, tick, phase, state, raw):
    where = f'{name} {tick} {phase}'
    keys, returns = OUTCOMES[name]
    pre = tick - (phase == 'present')
    post = tick - (phase != 'post_update')
    check_countdowns(state, raw, pre, post, returns, where)
    # The last prepass still sees 229. At 7EEA a returning player is
    # already active, but the shared counter has not been reset yet.
    restart = name == 'last-wait' and post == 1553
    counter = max(0, post - 1323) if post < 1553 or restart else 0
    require(state['reentry'] == [1, counter, 1204 if restart else 381], where + ': shared wait')
    require(state['flow'] == [0, 0, 0, int(restart), 0, 0, 3, int(restart)], where + ': intro state')
    if tick == 1553:
        expected = keys if phase == 'present' else [0, 0]
        require([p['waiting'][3] for p in state['players']] == expected, where + ': fire keys')
    if restart:
        require(state['logic_tick'] == 1204 and state['random_seed'] == 311237040,
                where + ': level reload timing or RNG')
        require([p['inventory'] for p in state['players']] == [[200, 18, 4, 0, 0], [200, 19, 6, 0, 0]],
                where + ': restart keeps counts and selects the small bomb')


if __name__ == '__main__':
    require(all('damage' in expected for expected in EXPECTED.values()), 'missing original damage recording')
    run_suite(__doc__, 'level2_shared_restart', EXPECTED, ROUTES, observe, tables=tables)
