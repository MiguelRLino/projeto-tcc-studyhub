/** Mesmas regras do backend (apps/alunos/services/senha_validator.py). */
const REGRAS_SENHA = [
  { texto: "Pelo menos 8 caracteres", atende: (s) => s.length >= 8 },
  { texto: "Uma letra maiúscula", atende: (s) => /[A-Z]/.test(s) },
  { texto: "Um número", atende: (s) => /\d/.test(s) },
  {
    texto: "Um caractere especial (ex.: ! @ # $ %)",
    atende: (s) => /[!@#$%^&*(),.?":{}|<>_\-+=[\]\\;'/`~]/.test(s),
  },
];

export function avaliarSenha(senha) {
  return REGRAS_SENHA.map(({ texto, atende }) => ({ texto, ok: atende(senha) }));
}

export function senhaAtendeRegras(senha) {
  return REGRAS_SENHA.every(({ atende }) => atende(senha));
}
