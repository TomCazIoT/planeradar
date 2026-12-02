import {
  Activity,
  BookOpen,
  ChartColumnStacked,
  LayoutDashboard,
  MapPin,
  Plane,
  Settings,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Tableau de bord", icon: LayoutDashboard },
  { to: "/sites", label: "Sites", icon: MapPin },
  { to: "/passages", label: "Journal des passages", icon: BookOpen },
  { to: "/statistiques", label: "Statistiques", icon: ChartColumnStacked },
  { to: "/etat-du-service", label: "État du service", icon: Activity },
  { to: "/configuration", label: "Configuration", icon: Settings },
];

interface AppShellProps {
  children: ReactNode;
  username: string;
  onLogout: () => void;
  logoutError: string | null;
}

export default function AppShell({ children, username, onLogout, logoutError }: AppShellProps) {
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Aller au contenu
      </a>

      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <Plane size={22} strokeWidth={2} />
          </span>
          <span className="brand-text">
            <strong>AirTracker</strong>
            <span>Observateur du ciel</span>
          </span>
        </div>

        <nav className="main-nav" aria-label="Navigation principale">
          <ul>
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  end={to === "/"}
                  className={({ isActive }) => (isActive ? "nav-link is-active" : "nav-link")}
                >
                  <Icon size={18} strokeWidth={2} aria-hidden="true" />
                  <span>{label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="sidebar-footer">
          <span className="muted">{username}</span>
          {logoutError && (
            <p className="field-error" role="alert">
              {logoutError}
            </p>
          )}
          <button className="button button--secondary" type="button" onClick={onLogout}>
            Se déconnecter
          </button>
        </div>
      </aside>

      <div className="app-body">
        <main id="main-content" className="content" tabIndex={-1}>
          {children}
        </main>
      </div>
    </div>
  );
}
