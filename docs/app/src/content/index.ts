const files = import.meta.glob('./*.md', {
  query: '?raw',
  import: 'default',
  eager: true,
});

export const contents = Object.fromEntries(
  Object.entries(files).map(([path, content]) => [
    path.replace('./', '').replace('.md', ''),
    content as string,
  ]),
);