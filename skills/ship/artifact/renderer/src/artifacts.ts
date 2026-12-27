import type { MDXInstance } from "astro";

export interface Frontmatter {
  title: string;
  description?: string;
  date?: string;
}

// artifact.py copies the repo's docs/artifacts/ into ./artifacts/ before a build.
const modules = import.meta.glob<MDXInstance<Frontmatter>>("./artifacts/**/*.{md,mdx}", { eager: true });

export const artifacts = Object.entries(modules)
  .map(([path, { Content, frontmatter }]) => ({
    slug: path.replace(/^\.\/artifacts\//, "").replace(/\.mdx?$/, ""),
    Content,
    frontmatter,
  }))
  .sort((a, b) => (b.frontmatter.date ?? "").localeCompare(a.frontmatter.date ?? ""));

export const homePath = `${import.meta.env.BASE_URL.replace(/\/$/, "")}/a/`;
