import { Link } from "react-router-dom";

export default function NotFoundPage() {
  return (
    <>
      <header className="page-header">
        <div>
          <h1>Page introuvable</h1>
          <p className="page-subtitle">Cette adresse ne correspond à aucune page d'AirTracker.</p>
        </div>
      </header>

      <section className="card">
        <p className="empty-state">Le lien est peut-être incomplet ou obsolète.</p>
        <Link className="button button--primary" to="/">
          Retour au tableau de bord
        </Link>
      </section>
    </>
  );
}
