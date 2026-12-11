export function EmptyState({ title }: { title: string }) {
  return (
    <div className="px-5 py-12 text-center">
      <h3 className="m-0 text-base font-medium text-[var(--muted)]">{title}</h3>
    </div>
  );
}
