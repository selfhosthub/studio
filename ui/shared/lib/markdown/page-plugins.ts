// ui/shared/lib/markdown/page-plugins.ts

import { HEX_COLOR, buttonTextOn } from '@/shared/lib/color';

interface MdNode {
  type: string;
  name?: string;
  value?: string;
  url?: string;
  attributes?: Record<string, string | null | undefined> | null;
  children?: MdNode[];
  data?: Record<string, unknown>;
}

const HIGHLIGHT = /==([^=\n]+?)==/g;

// True for a link a page button may point at: a site path, http(s) or mailto.
export function isSafeHref(href: string | null | undefined): href is string {
  if (!href) return false;
  const h = href.trim();
  return (h.startsWith('/') && !h.startsWith('//')) || /^https?:\/\//i.test(h) || /^mailto:/i.test(h);
}

// Splits ==text== inside a text node into highlighted runs.
function highlightRuns(value: string): MdNode[] | null {
  if (!value.includes('==')) return null;
  const out: MdNode[] = [];
  let last = 0;
  for (const m of value.matchAll(HIGHLIGHT)) {
    const at = m.index ?? 0;
    if (at > last) out.push({ type: 'text', value: value.slice(last, at) });
    out.push({ type: 'emphasis', data: { hName: 'mark' }, children: [{ type: 'text', value: m[1] }] });
    last = at + m[0].length;
  }
  if (out.length === 0) return null;
  if (last < value.length) out.push({ type: 'text', value: value.slice(last) });
  return out;
}

// Inline colors from a button's bg and color attributes, with readable text when only bg is set.
function buttonStyle(attrs: MdNode['attributes']): string | undefined {
  const bg = attrs?.bg && HEX_COLOR.test(attrs.bg) ? attrs.bg : null;
  const fg = attrs?.color && HEX_COLOR.test(attrs.color) ? attrs.color : null;
  const parts = [
    bg && `background-color:${bg};border-color:${bg}`,
    (fg || bg) && `color:${fg ?? buttonTextOn(bg as string)}`,
  ].filter(Boolean);
  return parts.length ? parts.join(';') : undefined;
}

// A ::button[Label]{href=... bg=#rrggbb color=#rrggbb} line as a paragraph holding one button link.
function buttonParagraph(node: MdNode): MdNode {
  const href = node.attributes?.href;
  const style = buttonStyle(node.attributes);
  const label = node.children?.length ? node.children : [{ type: 'text', value: href ?? '' }];
  if (!isSafeHref(href)) return { type: 'paragraph', children: label };
  return {
    type: 'paragraph',
    data: { hProperties: { className: ['page-button-row'] } },
    children: [
      {
        type: 'link',
        url: href.trim(),
        data: { hProperties: { className: ['btn-primary', 'page-button'], ...(style ? { style } : {}) } },
        children: label,
      },
    ],
  };
}

// Restores a directive this page does not use as the text that was typed.
function asTyped(node: MdNode): MdNode[] {
  const prefix = node.type === 'textDirective' ? ':' : node.type === 'leafDirective' ? '::' : ':::';
  const text: MdNode = { type: 'text', value: `${prefix}${node.name ?? ''}` };
  if (node.type === 'textDirective') return [text, ...(node.children ?? [])];
  return [{ type: 'paragraph', children: [text] }, ...(node.children ?? [])];
}

function transform(node: MdNode): void {
  if (!node.children) return;
  const next: MdNode[] = [];
  for (const child of node.children) {
    if (child.type === 'leafDirective' && child.name === 'button') {
      next.push(buttonParagraph(child));
      continue;
    }
    if (child.type === 'textDirective' || child.type === 'leafDirective' || child.type === 'containerDirective') {
      const restored = asTyped(child);
      restored.forEach(transform);
      next.push(...restored);
      continue;
    }
    if (child.type === 'text' && child.value) {
      const runs = highlightRuns(child.value);
      if (runs) {
        next.push(...runs);
        continue;
      }
    }
    transform(child);
    next.push(child);
  }
  node.children = next;
}

// Page markdown extras: ::button[Label]{href=/pricing} buttons and ==highlighted== text.
export const remarkPageExtras = () => (tree: unknown) => {
  transform(tree as MdNode);
};
