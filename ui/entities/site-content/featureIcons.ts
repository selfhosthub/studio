// ui/entities/site-content/featureIcons.ts

import {
  Bot,
  Brain,
  Cloud,
  Cpu,
  Database,
  GitBranch,
  Globe,
  Image as ImageIcon,
  Layers,
  Lock,
  Mic,
  Monitor,
  Music,
  Plug,
  Settings,
  Shield,
  Sparkles,
  Video,
  Workflow,
  Zap,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';

export interface FeatureIconOption {
  value: string;
  label: string;
  Icon: LucideIcon;
}

/** Icons a feature block can show, sorted by label. */
export const FEATURE_ICONS: FeatureIconOption[] = [
  { value: 'bot', label: 'Bot', Icon: Bot },
  { value: 'brain', label: 'Brain / AI', Icon: Brain },
  { value: 'cloud', label: 'Cloud', Icon: Cloud },
  { value: 'cpu', label: 'CPU', Icon: Cpu },
  { value: 'database', label: 'Database', Icon: Database },
  { value: 'git-branch', label: 'Git Branch', Icon: GitBranch },
  { value: 'globe', label: 'Globe', Icon: Globe },
  { value: 'image', label: 'Image', Icon: ImageIcon },
  { value: 'layers', label: 'Layers', Icon: Layers },
  { value: 'lock', label: 'Lock', Icon: Lock },
  { value: 'mic', label: 'Microphone', Icon: Mic },
  { value: 'monitor', label: 'Monitor', Icon: Monitor },
  { value: 'music', label: 'Music', Icon: Music },
  { value: 'plug', label: 'Plug', Icon: Plug },
  { value: 'settings', label: 'Settings', Icon: Settings },
  { value: 'shield', label: 'Shield', Icon: Shield },
  { value: 'sparkles', label: 'Sparkles', Icon: Sparkles },
  { value: 'video', label: 'Video', Icon: Video },
  { value: 'workflow', label: 'Workflow', Icon: Workflow },
  { value: 'zap', label: 'Zap', Icon: Zap },
];

export const FEATURE_ICON_MAP: Record<string, LucideIcon> = Object.fromEntries(
  FEATURE_ICONS.map(({ value, Icon }) => [value, Icon]),
);
