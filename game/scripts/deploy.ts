/** Sends dist/ to the gh-pages branch, as a single commit so old tiles do not pile up. Usage: npm run deploy */
import { execFileSync } from 'node:child_process';
import { rmSync, writeFileSync } from 'node:fs';

const git = (cwd: string, ...args: string[]) => execFileSync('git', args, { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'] }).trim();
const remote = git('.', 'remote', 'get-url', 'origin');
const author = ['user.name', 'user.email'].flatMap((key) => ['-c', `${key}=${git('.', 'config', key)}`]);

writeFileSync('dist/.nojekyll', ''); // GitHub Pages: serve the files as they are
git('dist', 'init', '-q', '-b', 'gh-pages');
git('dist', 'config', 'core.autocrlf', 'false');
git('dist', 'add', '-A');
git('dist', ...author, 'commit', '-q', '-m', `Publish ${git('.', 'rev-parse', '--short', 'HEAD')}`);
git('dist', 'push', '-f', remote, 'gh-pages');
rmSync('dist', { recursive: true, force: true });
