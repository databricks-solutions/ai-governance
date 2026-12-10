"""Exercise the deploy helper's smoke gate with fake CLI and HTTP executables."""
import os
import subprocess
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
        ['bash', str(helper), '--profile', 'offline-test', '--smoke'],
        env=env, check=False, capture_output=True, text=True, timeout=10,
    )
    assert (result.returncode == 0) == succeeds, result.stdout + result.stderr
    assert ('==> Done.' in result.stdout) == succeeds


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
    result = subprocess.run(['bash', str(build)], env=env, check=False,
                            capture_output=True, text=True, timeout=10)
    assert (result.returncode == 0) == succeeds, result.stdout + result.stderr
