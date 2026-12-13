import { useLayoutEffect, useRef, useState } from "react";
import { GoogleLogin } from "@react-oauth/google";

const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";
const LARGURA_MAXIMA = 340;

/** Botão "Continuar com o Google" usado no login e no cadastro. */
export default function BotaoGoogle({ dica, carregando, onCredential, onErro }) {
  const areaRef = useRef(null);
  // O botão do Google só aceita largura em pixels: mede o espaço disponível.
  const [largura, setLargura] = useState(0);

  useLayoutEffect(() => {
    const area = areaRef.current;
    if (!area) return undefined;
    const medir = () => setLargura(Math.min(LARGURA_MAXIMA, Math.floor(area.clientWidth)));
    medir();
    const observador = new ResizeObserver(medir);
    observador.observe(area);
    return () => observador.disconnect();
  }, []);

  if (!googleClientId) {
    return (
      <p className="auth-google-missing">
        Para habilitar o botão Google, defina <code>VITE_GOOGLE_CLIENT_ID</code> no{" "}
        <code>.env</code> do frontend.
      </p>
    );
  }

  return (
    <>
      <div className="auth-divider" role="separator">
        <span>ou</span>
      </div>
      <p className="auth-google-hint">{dica}</p>
      <div
        ref={areaRef}
        className={`auth-google-wrap${carregando ? " auth-google-wrap--busy" : ""}`}
      >
        {largura > 0 ? (
          <GoogleLogin
            onSuccess={(res) => onCredential(res.credential)}
            onError={() => onErro("Não foi possível usar o Google. Tente de novo.")}
            theme="filled_black"
            size="large"
            text="continue_with"
            shape="pill"
            width={largura}
            locale="pt-BR"
          />
        ) : null}
      </div>
    </>
  );
}
