import PasswordForm from "../components/PasswordForm";

export default function AccountPage() {
  return (
    <>
      <header className="page-header">
        <div>
          <h1>Mon mot de passe</h1>
          <p className="page-subtitle">
            Les autres sessions ouvertes sur ce compte seront fermées.
          </p>
        </div>
      </header>
      <section className="card account-card">
        <PasswordForm />
      </section>
    </>
  );
}
