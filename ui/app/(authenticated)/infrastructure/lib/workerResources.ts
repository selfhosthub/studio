// ui/app/(authenticated)/infrastructure/lib/workerResources.ts

import type { WorkerResources } from '@/shared/api';

// Megabytes as whole gigabytes, or megabytes under 1 GB
function formatSize(mb: number): string {
  if (mb >= 1024) return `${Math.round(mb / 1024)} GB`;
  return `${mb} MB`;
}

/** What a worker's machine has, as "16 cores, 64 GB, RTX 4090 24 GB"; "not reported" when it sent nothing. */
export function formatResources(resources?: WorkerResources | null): string {
  const parts: string[] = [];
  const cores = resources?.cpu_cores;
  if (cores) parts.push(cores === 1 ? '1 core' : `${cores} cores`);
  if (resources?.memory_total_mb) parts.push(formatSize(resources.memory_total_mb));
  for (const gpu of resources?.gpus ?? []) {
    const gpuParts = [gpu.name, gpu.memory_mb ? formatSize(gpu.memory_mb) : null].filter(Boolean);
    if (gpuParts.length) parts.push(gpuParts.join(' '));
  }
  return parts.length ? parts.join(', ') : 'not reported';
}
