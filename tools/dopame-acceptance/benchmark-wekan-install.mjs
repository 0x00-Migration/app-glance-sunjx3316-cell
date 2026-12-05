import { execFileSync } from 'node:child_process';
import { mkdtemp, rm, stat } from 'node:fs/promises';
import { join } from 'node:path';

const bench = process.argv[2];
const workers = join(bench, 'backend', 'workers');
const release = join(workers, 'release');
const bun = join(release, 'bun');
const installers = {
  baseline: join(bench, 'baseline.mjs'),
  candidate: join(workers, 'install.mjs'),
};
const run = `
  const { install } = await import(process.argv[1]);
  const phases = [];
  const start = performance.now();
  await install(process.argv[2], process.argv[3], phase => phases.push(phase));
  console.log(JSON.stringify({ phases, milliseconds: performance.now() - start, peakKiB: process.resourceUsage().maxRSS }));
`;
const samples = { baseline: [], candidate: [] };
for (let pair = 0; pair < 6; pair++) {
  const order = pair % 2 ? ['candidate', 'baseline'] : ['baseline', 'candidate'];
  for (const name of order) {
    const data = await mkdtemp(join(bench, name + '-'));
    try {
      const results = [];
      for (const phases of [['verify', 'extract'], []]) {
        const output = execFileSync(bun, ['--no-install', '-e', run, installers[name], release, data], { encoding: 'utf8' });
        const result = JSON.parse(output);
        if (result.phases.join(',') !== phases.join(',')) throw new Error('Unexpected installation phases for ' + name);
        results.push(result);
      }
      samples[name].push({ cold: results[0], cached: results[1] });
    } finally {
      await rm(data, { recursive: true, force: true });
    }
  }
}

const median = values => {
  const sorted = [...values].sort((a, b) => a - b);
  return (sorted[2] + sorted[3]) / 2;
};
const medians = {};
for (const [name, runs] of Object.entries(samples)) {
  medians[name] = {};
  for (const state of ['cold', 'cached']) {
    medians[name][state] = {
      milliseconds: Math.round(median(runs.map(pair => pair[state].milliseconds))),
      peakKiB: Math.round(median(runs.map(pair => pair[state].peakKiB))),
    };
  }
}
const archive = await stat(join(release, 'wekan.tar.gz'));
console.log(JSON.stringify({ archiveBytes: archive.size, medians, samples }, null, 2));
