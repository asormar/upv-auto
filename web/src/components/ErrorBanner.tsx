/** The one place an error shows in the friends dialog: under what caused it. */
export function ErrorBanner({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p className="aviso aviso--error" role="alert">
      {message}
    </p>
  );
}
