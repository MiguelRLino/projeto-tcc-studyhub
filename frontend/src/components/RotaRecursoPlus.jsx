import { Navigate, Outlet } from "react-router-dom";
import useAssinatura from "../hooks/useAssinatura";

/** Só libera a rota se o plano do aluno incluir o recurso. */
export default function RotaRecursoPlus({ recurso }) {
  const { carregando, erro, temRecurso } = useAssinatura();

  if (carregando) {
    return <p className="shell-empty">Carregando…</p>;
  }
  // Se a consulta do plano falhou, a própria página mostra o erro do backend.
  if (!erro && !temRecurso(recurso)) {
    return (
      <Navigate to={`/upgrade?recurso=${encodeURIComponent(recurso)}`} replace />
    );
  }
  return <Outlet />;
}
