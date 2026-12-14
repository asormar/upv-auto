import { useEffect, useRef, useState } from "react";
import { People } from "./icons";

/**
 * The topbar's way into the friends dialog. Its badge counts friend requests
 * and group invitations waiting for an answer, and pops when there are more.
 */
export function FriendsButton({
  requests,
  invitations,
  loading,
  onOpen,
}: {
  requests: number;
  invitations: number;
  loading: boolean;
  onOpen: () => void;
}) {
  const incoming = requests + invitations;
  const label = [
    "Amigos",
    requests > 0 && `${requests} ${requests === 1 ? "solicitud pendiente" : "solicitudes pendientes"}`,
    invitations > 0 && `${invitations} ${invitations === 1 ? "invitación" : "invitaciones"} a un grupo`,
  ];
  const [pops, setPops] = useState(0);
  const previous = useRef<number | null>(null);

  useEffect(() => {
    // What the first read finds is not news.
    if (loading) return;
    if (previous.current !== null && incoming > previous.current) setPops((count) => count + 1);
    previous.current = incoming;
  }, [incoming, loading]);

  return (
    <button
      className="boton-icono"
      type="button"
      onClick={onOpen}
      title="Amigos"
      aria-label={label.filter(Boolean).join(", ")}
    >
      <People />
      {incoming > 0 && (
        // Keyed by the pop count so every increase starts the animation again.
        <span className={`insignia${pops > 0 ? " pop" : ""}`} key={pops} aria-hidden="true">
          {incoming}
        </span>
      )}
    </button>
  );
}
