import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  BarChart3,
  BookMarked,
  BookOpen,
  CalendarDays,
  CheckSquare,
  Clock,
  Crown,
  GraduationCap,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  Sparkles,
  User,
  Users,
  X,
} from "lucide-react";
import {
  ehResponsavel,
  limparSessao,
} from "../../services/authService";
import useAssinatura from "../../hooks/useAssinatura";
import "../../styles/shell.css";
import "../../styles/responsaveis.css";
import "../../styles/planos.css";

function NavItem({ to, end, icon: Icon, label, locked, onLocked }) {
  if (locked) {
    return (
      <button
        type="button"
        className="linkish shell-nav-locked"
        onClick={onLocked}
      >
        <Icon size={18} />
        {label}
        <Lock size={14} className="shell-nav-lock" aria-hidden />
      </button>
    );
  }
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) => (isActive ? "shell-nav-active" : undefined)}
    >
      <Icon size={18} />
      {label}
    </NavLink>
  );
}

export default function AppLayout() {
  const navigate = useNavigate();
  const responsavel = ehResponsavel();
  const { temRecurso } = useAssinatura();
  const [menuAberto, setMenuAberto] = useState(false);

  function handleSair() {
    limparSessao();
    navigate("/login", { replace: true });
  }

  function irUpgrade(recurso) {
    navigate(`/upgrade?recurso=${encodeURIComponent(recurso)}`);
  }

  return (
    <div className="shell-root">
      <aside className={`shell-sidebar${menuAberto ? " is-open" : ""}`}>
        <div className="shell-brand">
          <div className="shell-brand-icon" aria-hidden>
            <GraduationCap size={22} strokeWidth={2} />
          </div>
          <div className="shell-brand-text">
            <strong>StudyHub</strong>
            <span>
              {responsavel ? "Acompanhamento familiar" : "Organize seus estudos"}
            </span>
          </div>
          <button
            type="button"
            className="shell-menu-btn"
            aria-label={menuAberto ? "Fechar menu" : "Abrir menu"}
            aria-expanded={menuAberto}
            aria-controls="shell-menu"
            onClick={() => setMenuAberto((aberto) => !aberto)}
          >
            {menuAberto ? <X size={22} /> : <Menu size={22} />}
          </button>
        </div>

        <nav
          id="shell-menu"
          className="shell-nav"
          onClick={() => setMenuAberto(false)}
        >
          {responsavel ? (
            <>
              <NavItem
                to="/responsavel"
                end
                icon={LayoutDashboard}
                label="Dashboard"
              />
              <NavItem to="/responsavel/alunos" icon={Users} label="Meus Alunos" />
              <NavItem to="/responsavel/perfil" icon={User} label="Perfil" />
            </>
          ) : (
            <>
              <NavItem
                to="/dashboard"
                end
                icon={LayoutDashboard}
                label="Dashboard"
              />
              <NavItem to="/disciplinas" icon={BookOpen} label="Disciplinas" />
              <NavItem to="/tarefas" icon={CheckSquare} label="Tarefas" />
              <NavItem to="/sessoes" icon={Clock} label="Sessões de Estudo" />
              <NavItem to="/calendario" icon={CalendarDays} label="Calendário" />
              <NavItem to="/relatorios" icon={BarChart3} label="Relatórios" />
              <NavItem
                to="/cadernos"
                icon={BookMarked}
                label="Caderno Digital"
                locked={!temRecurso("caderno_digital")}
                onLocked={() => irUpgrade("caderno_digital")}
              />
              <NavItem
                to="/assistente"
                icon={Sparkles}
                label="Assistente IA"
                locked={!temRecurso("assistente_ia")}
                onLocked={() => irUpgrade("assistente_ia")}
              />
              <NavItem
                to="/perfil"
                icon={Users}
                label="Responsáveis"
                locked={!temRecurso("responsaveis")}
                onLocked={() => irUpgrade("responsaveis")}
              />
              <NavItem to="/planos" icon={Crown} label="Planos" />
              <NavItem to="/perfil" icon={User} label="Perfil" />
            </>
          )}
        </nav>

        <div className="shell-nav-footer">
          <button type="button" className="linkish" onClick={handleSair}>
            <LogOut size={18} />
            Sair
          </button>
        </div>
      </aside>

      <main className="shell-main">
        <Outlet />
      </main>
    </div>
  );
}
