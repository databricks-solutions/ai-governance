"""Exercise the deploy helper's smoke gate with fake CLI and HTTP executables."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ('status', 'body', 'succeeds'),
    [
        (200, '{"choices":[{"message":{"content":"ok"}}]}', True),
        (201, '{"choices":[{}]}', True),
        (200, '{}', False),
        (200, '{"choices":[]}', False),
        (200, '{"choices":"invalid"}', False),
        (200, 'invalid JSON', False),
        (302, '{"choices":[{}]}', False),
        (401, '{"error":"unauthorized"}', False),
        (503, '{"choices":[{}]}', False),
    ],
)
def test_smoke_requires_successful_completion(tmp_path, status, body, succeeds):
    cli = tmp_path / 'databricks'
    cli.write_text('''#!/bin/sh
case "$1 $2" in
  "bundle validate") echo '{"resources":{"apps":{"intelligent_ai_finops_v2":{"name":"finops-test"}}}}' ;;
  "apps get") echo '{"url":"https://offline.invalid"}' ;;
  "auth token") echo '{"access_token":"offline-test"}' ;;
esac
''')
    curl = tmp_path / 'curl'
    curl.write_text('''#!/bin/sh
printf '%s\\n%s' "$SMOKE_BODY" "$SMOKE_STATUS"
if [ "$SMOKE_STATUS" -ge 400 ]; then exit 22; fi
''')
    for executable in (cli, curl):
        executable.chmod(0o755)
    env = dict(os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}',
               SMOKE_STATUS=str(status), SMOKE_BODY=body)
    helper = Path(__file__).resolve().parents[1] / 'deploy.sh'
    result = subprocess.run(
        ['/bin/bash', str(helper), '--profile', 'offline-test', '--smoke'],
        env=env, check=False, capture_output=True, text=True, timeout=10,
    )
    assert (result.returncode == 0) == succeeds, result.stdout + result.stderr
    assert ('==> Done.' in result.stdout) == succeeds
    assert ('smoke call failed - if this is a first run' in result.stderr) == (not succeeds)


@pytest.mark.parametrize(
    ('ci_status', 'build_status', 'produce_output', 'succeeds'),
    [(0, 0, True, True), (1, 0, True, False),
     (0, 1, True, False), (0, 0, False, False)],
)
def test_bundle_build_requires_output(tmp_path, ci_status, build_status, produce_output, succeeds):
    app_dir = Path(__file__).resolve().parents[1]
    build = tmp_path / 'build.sh'
    build.write_text((app_dir / 'build.sh').read_text())
    npm = tmp_path / 'npm'
    npm.write_text('''#!/bin/sh
if [ "$1" = ci ]; then exit "$CI_STATUS"; fi
if [ "$PRODUCE_OUTPUT" = true ]; then
  mkdir -p dist
  echo '<html></html>' > dist/index.html
fi
exit "$BUILD_STATUS"
''')
    npm.chmod(0o755)
    env = dict(os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}',
               CI_STATUS=str(ci_status), BUILD_STATUS=str(build_status),
               PRODUCE_OUTPUT=str(produce_output).lower(), FINOPS_SKIP_FRONTEND_BUILD='0')
    result = subprocess.run(['/bin/bash', str(build)], env=env, check=False,
                            capture_output=True, text=True, timeout=10)
    assert (result.returncode == 0) == succeeds, result.stdout + result.stderr


@pytest.mark.parametrize('has_output', [False, True])
def test_skip_frontend_build_requires_output_without_npm(tmp_path, has_output):
    app_dir = Path(__file__).resolve().parents[1]
    build = tmp_path / 'build.sh'
    build.write_text((app_dir / 'build.sh').read_text())
    npm = tmp_path / 'npm'
    npm.write_text('#!/bin/sh\ntouch npm-called\nexit 1\n')
    npm.chmod(0o755)
    if has_output:
        (tmp_path / 'dist').mkdir()
        (tmp_path / 'dist/index.html').write_text('<html></html>')
    env = dict(os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}',
               FINOPS_SKIP_FRONTEND_BUILD='1')
    result = subprocess.run(['/bin/bash', str(build)], env=env, check=False,
                            capture_output=True, text=True, timeout=10)
    assert (result.returncode == 0) == has_output, result.stdout + result.stderr
    assert not (tmp_path / 'npm-called').exists()
    if not has_output:
        assert 'did not produce dist/index.html' in result.stderr


@pytest.mark.parametrize('extra_args,variables,deploy_only', [
    ([], [], []),
    (['--', '--force-lock', '--auto-approve'], [], ['--force-lock', '--auto-approve']),
    (['--var', 'app_name=finops-test', '--', '--force-lock', '--auto-approve',
      '--var', 'demo_mode=true'],
     ['--var', 'app_name=finops-test', '--var', 'demo_mode=true'],
     ['--force-lock', '--auto-approve']),
])
def test_bundle_flags_stay_scoped_to_deploy(tmp_path, extra_args, variables, deploy_only):
    cli = tmp_path / 'databricks'
    cli.write_text(f"""#!{sys.executable}
import json
import os
import sys

with open(os.environ['CLI_LOG'], 'a') as log:
    print(json.dumps(sys.argv[1:]), file=log)
if sys.argv[1:3] == ['bundle', 'validate']:
    print(json.dumps({{'resources': {{'apps': {{
        'intelligent_ai_finops_v2': {{'name': 'finops-test'}}
    }}}}}}))
elif sys.argv[1:3] == ['apps', 'get']:
    print('{{}}')
""")
    cli.chmod(0o755)
    log = tmp_path / 'calls.jsonl'
    env = dict(os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}', CLI_LOG=str(log))
    helper = Path(__file__).resolve().parents[1] / 'deploy.sh'
    result = subprocess.run(
        ['/bin/bash', str(helper), '--profile', 'offline-test', *extra_args],
        env=env, check=False, capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    for command in ('validate', 'deploy', 'run'):
        args = next(call for call in calls if call[:2] == ['bundle', command])
        for index in range(0, len(variables), 2):
            position = args.index(variables[index + 1])
            assert args[position - 1] == variables[index]
        for flag in deploy_only:
            assert (flag in args) == (command == 'deploy')
        assert '' not in args
