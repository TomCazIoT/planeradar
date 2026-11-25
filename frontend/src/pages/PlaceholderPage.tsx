interface PlaceholderPageProps {
  title: string;
  description: string;
}

export default function PlaceholderPage({ title, description }: PlaceholderPageProps) {
  return (
    <>
      <header className="page-header">
        <div>
          <h1>{title}</h1>
          <p className="page-subtitle">{description}</p>
        </div>
      </header>

      <section className="card">
        <p className="empty-state">Cette section sera disponible dans une prochaine étape.</p>
      </section>
    </>
  );
}
