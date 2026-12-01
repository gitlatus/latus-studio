"""Access to the latus-studio Odoo.sh sandbox database via the JSON-2 API.

Reading is the default. Any other method (create, write, unlink, action_*, ...) is refused unless --write is given.
The API key is read from the environment variable ODOO_MCP_KEY and never printed.
Only for the latus-studio sandbox, never for the latus instance or customer databases.

Environment:
    ODOO_MCP_KEY  API key of an Odoo user (required)
    ODOO_URL      base URL, default: the stage build of latus-studio
    ODOO_DB       database name, only needed if the server hosts several databases

Examples:
    py -I tools/odoo_sandbox.py --version
    py -I tools/odoo_sandbox.py ir.module.module search_read --domain "[[\"state\",\"=\",\"installed\"]]" --fields name
    py -I tools/odoo_sandbox.py res.partner search_count
    py -I tools/odoo_sandbox.py res.partner create --write --kwargs "{\"vals_list\": [{\"name\": \"Demo AG\"}]}"
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_URL = 'https://gitlatus-latus-studio-stage-43105357.dev.odoo.com'
READ_METHODS = {'search_read', 'search_count', 'read', 'fields_get'}


def post(url, payload, headers):
    request = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method='POST')
    try:
        # Module installs can take minutes.
        with urllib.request.urlopen(request, timeout=300) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        body = error.read().decode(errors='replace')
        sys.exit(f'HTTP {error.code}: {body[:500]}')


def main():
    parser = argparse.ArgumentParser(description='Odoo JSON-2 client for the latus-studio sandbox')
    parser.add_argument('model', nargs='?')
    parser.add_argument('method', nargs='?', default='search_read')
    parser.add_argument('--domain', default='[]', help='JSON domain, e.g. [["state","=","installed"]]')
    parser.add_argument('--fields', default='', help='comma-separated field names')
    parser.add_argument('--ids', default='', help='comma-separated record ids')
    parser.add_argument('--limit', type=int, default=20)
    parser.add_argument('--kwargs', help='JSON object sent as the request body (overrides the options above)')
    parser.add_argument('--write', action='store_true', help='allow methods that are not read methods')
    parser.add_argument('--version', action='store_true', help='show server version (no API key needed)')
    args = parser.parse_args()

    base = os.environ.get('ODOO_URL', DEFAULT_URL).rstrip('/')

    if args.version:
        result = post(f'{base}/web/webclient/version_info', {'jsonrpc': '2.0', 'params': {}},
                      {'Content-Type': 'application/json'})
        print(json.dumps(result.get('result', result), indent=2))
        return

    if not args.model:
        parser.error('model is required unless --version is given')
    if args.method not in READ_METHODS and not args.write:
        sys.exit(f'Refused: {args.method} is not a read method. Add --write to allow it.')

    key = os.environ.get('ODOO_MCP_KEY')
    if not key:
        sys.exit('ODOO_MCP_KEY is not set.')
    headers = {'Authorization': f'bearer {key}', 'Content-Type': 'application/json'}
    if os.environ.get('ODOO_DB'):
        headers['X-Odoo-Database'] = os.environ['ODOO_DB']

    ids = [int(i) for i in args.ids.split(',') if i]
    fields = [f for f in args.fields.split(',') if f]
    if args.kwargs:
        payload = json.loads(args.kwargs)
    elif args.method == 'search_read':
        payload = {'domain': json.loads(args.domain), 'fields': fields, 'limit': args.limit}
    elif args.method == 'search_count':
        payload = {'domain': json.loads(args.domain)}
    elif args.method == 'read':
        payload = {'ids': ids, 'fields': fields}
    elif args.method == 'fields_get':
        payload = {'attributes': ['string', 'type', 'relation', 'required']}
    else:
        payload = {'ids': ids}

    print(json.dumps(post(f'{base}/json/2/{args.model}/{args.method}', payload, headers), indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
