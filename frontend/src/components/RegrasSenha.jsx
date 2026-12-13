import { avaliarSenha } from "../utils/senha";

export function RegraSenha({ ok, children }) {
  return (
    <li className={ok ? "ok" : ""}>
      <span className="auth-regra-dot" aria-hidden />
      {children}
    </li>
  );
}

/** Lista de requisitos da senha; `children` acrescenta regras próprias da tela. */
export default function RegrasSenha({ senha, children }) {
  return (
    <ul className="auth-regras-senha" aria-label="Requisitos da senha">
      {avaliarSenha(senha).map(({ texto, ok }) => (
        <RegraSenha key={texto} ok={ok}>
          {texto}
        </RegraSenha>
      ))}
      {children}
    </ul>
  );
}
