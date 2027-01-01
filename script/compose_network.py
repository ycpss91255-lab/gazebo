import json
import re
import sys


def mapping(value):
    if not re.fullmatch(r'[1-9][0-9]{0,4}', value) or int(value) > 65535:
        raise SystemExit('Invalid stream port')
    return f'127.0.0.1:{value}:{value}'


def network(service, env):
    if env.get('ROS_AUTOMATIC_DISCOVERY_RANGE') == 'SUBNET':
        return {'network_mode': 'host'}
    if env.get('GZ_RELAY') or env.get('GZ_IP') != '127.0.0.1':
        raise SystemExit('LAN interfaces and relays require SUBNET')
    if service != 'stream':
        return {'network_mode': 'bridge'}
    ports = [mapping(env.get('GZ_WS_PORT') or ws), mapping(env.get('SERVE_PORT') or serve)]
    return {'network_mode': 'bridge', 'ports': ports}


ws, serve = sys.argv[1:]
services = json.load(sys.stdin)['services']
json.dump({'services': {name: network(name, config['environment'])
                        for name, config in services.items()}}, sys.stdout)
