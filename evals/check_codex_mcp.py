"""Verify the four MCP tools, plugin build and project roots in an ephemeral Codex thread without a model call."""

import argparse
import json
import re
import subprocess
import sys
import threading
import tomllib
from pathlib import Path


REQUIRED = {"ask", "execute", "show_interview", "test_run"}


def operation(key, **args):
    return {"operation":key, "arguments":args}


def check_inventory(tools):
    names = set(tools)
    if names != REQUIRED or len(tools) != len(names):
        raise ValueError(f'MCP tool mismatch. Missing {sorted(REQUIRED - names)}, unexpected {sorted(names - REQUIRED)}')


def check_server(row, expected_build=None):
    if row.get('pluginId') != 'spydell@spydell':
        raise ValueError('Expected MCP from spydell@spydell. Check for a project or user MCP override.')
    server = row.get('serverInfo') or {}
    with (Path(__file__).resolve().parents[1] / 'pyproject.toml').open('rb') as stream:
        version = tomllib.load(stream)['project']['version']
    actual = server.get('version')
    if (server.get('name') != 'spydell' or not isinstance(actual, str)
            or not re.fullmatch(re.escape(version) + r'\+[0-9a-f]{64}', actual)):
        raise ValueError(f'Expected spydell MCP {version} with a build fingerprint, got {actual}')
    if expected_build is not None and actual != expected_build:
        raise ValueError(f'Unexpected MCP build: {actual}')


def check_project(actual, project):
    for key in ('root', 'planning'):
        path = actual.get(key)
        if not isinstance(path, str) or not Path(path).is_absolute() or Path(path).resolve() != project:
            raise ValueError(f'MCP uses a different directory for {key}')
    if actual.get('status') not in ('ok', 'unknown', 'warning'):
        raise ValueError(f"OpenSpec configuration error: {actual.get('warnings', [])}")


def inspect(project, change=None, expected_build=None):
    with subprocess.Popen(['codex', 'app-server'], cwd=project, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as proc:
        # Allow the plugin's 180-second cold start plus the OpenSpec read.
        timer = threading.Timer(240, proc.kill)
        timer.start()
        try:
            def request(number, method, params):
                proc.stdin.write(json.dumps({'id': number, 'method': method, 'params': params}) + '\n')
                proc.stdin.flush()
                for line in proc.stdout:
                    response = json.loads(line)
                    if response.get('id') == number:
                        if 'error' in response:
                            raise ValueError(f'{method}: {response["error"].get("message", "error")}')
                        return response['result']
                raise ValueError('Codex app-server did not respond')

            request(1, 'initialize', {'clientInfo': {'name':'spydell-mcp-check', 'version':'1'},
                                      'capabilities': {'experimentalApi':True}})
            proc.stdin.write(json.dumps({'method':'initialized', 'params':{}}) + '\n')
            proc.stdin.flush()
            thread = request(2, 'thread/start', {'cwd':str(project), 'ephemeral':True})
            if Path(thread['cwd']).resolve() != project:
                raise ValueError('Codex selected a different project directory')
            thread_id = thread['thread']['id']
            rows = request(3, 'mcpServerStatus/list', {'threadId':thread_id, 'serverName':'spydell'})['data']
            if len(rows) != 1:
                raise ValueError('Expected exactly one Spydell MCP server')
            row = rows[0]
            if row.get('toolsError'):
                raise ValueError('MCP startup failed: ' + row['toolsError'])
            check_server(row, expected_build)
            tools = row.get('tools', {})
            check_inventory(tools)
            result = {'status':'ok', 'root':str(project), 'plugin':row.get('pluginId'),
                      'server':row.get('serverInfo'), 'tools':sorted(tools)}
            config = request(4, 'mcpServer/tool/call', {'threadId':thread_id, 'server':'spydell',
                'tool':'execute', 'arguments':operation('config.check')})
            if config.get('isError'):
                raise ValueError('MCP could not verify the project root')
            content = next(item['text'] for item in config['content'] if item.get('type') == 'text')
            actual = json.loads(content)
            check_project(actual, project)
            result.update(planning=actual['planning'], config=actual)
            if change:
                answer = request(5, 'mcpServer/tool/call', {'threadId':thread_id, 'server':'spydell',
                    'tool':'execute', 'arguments':operation('next',change=change)})
                if answer.get('isError'):
                    raise ValueError('MCP could not read the selected change')
                content = next(item['text'] for item in answer['content'] if item.get('type') == 'text')
                data = json.loads(content)
                if data.get('change') != change or data.get('operation') != 'next' or not data.get('step'):
                    raise ValueError('MCP returned a different change or an incomplete response')
                result['change'] = {'name':change, 'step':data.get('step'), 'issues':data.get('issues', [])}
            return result
        finally:
            timer.cancel()
            proc.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd(), help='Project directory to verify')
    parser.add_argument('--change', help='Read the next step for this OpenSpec change')
    parser.add_argument('--expect-build', help='Full server version as VERSION+SHA256')
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.root.resolve(strict=True), args.change, args.expect_build), ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration) as error:
        print(json.dumps({'status':'problem', 'error':str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
