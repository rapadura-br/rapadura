export function SignOut({ reviewer }: { reviewer: string }) {
  return (
    <form method="post" action="/sair">
      {reviewer} <button type="submit">Sair</button>
    </form>
  );
}
