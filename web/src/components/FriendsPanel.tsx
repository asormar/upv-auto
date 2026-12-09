import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import type { Friend } from "../api";
import type { FriendsState } from "../api/useFriends";
import { messageOf } from "../friendsMessages";
import { AddFriend } from "./AddFriend";
import { FriendRow, RemoveButton, RequestActions, WithdrawButton } from "./FriendRow";
import { ErrorBanner } from "./ErrorBanner";
import { YourCode } from "./YourCode";

type Section = "incoming" | "outgoing" | "friend";
type PanelNotice = { id: number; text: string; kind: "exito" | "error" };

const NOTICE_MS = 6000;

function Block({
  title,
  titleId,
  count,
  error,
  children,
}: {
  title: string;
  titleId: string;
  count?: number;
  error: string | null;
  children: ReactNode;
}) {
  return (
    <section className="seccion" aria-labelledby={titleId}>
      <h3 id={titleId}>
        {title}
        {count !== undefined && <span className="nota"> · {count}</span>}
      </h3>
      {children}
      <ErrorBanner message={error} />
    </section>
  );
}

/**
 * The "Amigos" tab, most urgent first: requests waiting for an answer, then
 * adding someone, then the friends, then what is still waiting on them.
 * Sections with nothing in them are left out; with nothing at all, the tab
 * explains what friends are for and the add field is the way forward.
 */
export function FriendsPanel({
  state,
  onFocusLost,
}: {
  state: FriendsState;
  /** A row's buttons disappear when its request is answered, taking the focus along. */
  onFocusLost: () => void;
}) {
  const { friends, profile, loading, highlightIds } = state;

  // Rows that exist when the tab opens do not animate; later ones do.
  const [settled, setSettled] = useState(false);
  useEffect(() => setSettled(true), []);

  // One row at a time is busy; its error shows under its section.
  const [pending, setPending] = useState<string | null>(null);
  const [listError, setListError] = useState<{ section: Section; message: string } | null>(null);

  // Transient notices (sent, copied…) at the top of the panel, as in the maqueta.
  const [notice, setNotice] = useState<PanelNotice | null>(null);
  const noticeId = useRef(0);
  const showNote = useCallback((text: string, kind: "exito" | "error" = "exito") => {
    setNotice({ id: ++noticeId.current, text, kind });
  }, []);
  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(null), NOTICE_MS);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const run = async (section: Section, friend: Friend, action: () => Promise<void>) => {
    setPending(friend.id);
    setListError(null);
    try {
      await action();
    } catch (cause) {
      setListError({ section, message: messageOf(cause) });
    } finally {
      setPending(null);
      // After React has committed the list without the row, not before. A row
      // that only asked «¿Seguro?» keeps its own place, buttons included.
      window.setTimeout(() => {
        if (!document.activeElement || document.activeElement === document.body) onFocusLost();
      }, 100);
    }
  };

  const incoming = friends.filter((friend) => friend.relation === "incoming");
  const outgoing = friends.filter((friend) => friend.relation === "outgoing");
  const accepted = friends.filter((friend) => friend.relation === "friend");
  const errorFor = (section: Section) => (listError?.section === section ? listError.message : null);
  const empty = friends.length === 0;

  const row = (friend: Friend, actions: ReactNode) => (
    <FriendRow key={friend.id} friend={friend} entering={settled} highlighted={highlightIds.has(friend.id)}>
      {actions}
    </FriendRow>
  );

  return (
    <>
      {notice && (
        <p
          className={`aviso ${notice.kind === "error" ? "aviso--error" : "aviso--exito"}`}
          role={notice.kind === "error" ? "alert" : "status"}
          key={notice.id}
        >
          {notice.text}
        </p>
      )}

      {incoming.length > 0 && (
        <Block title="Solicitudes" titleId="amigos-solicitudes" count={incoming.length} error={errorFor("incoming")}>
          <ul className="amigos-lista">
            {incoming.map((friend) =>
              row(
                friend,
                <RequestActions
                  alias={friend.alias}
                  disabled={pending === friend.id}
                  onAccept={() => void run("incoming", friend, () => state.respond(friend.id, true))}
                  onDecline={() => void run("incoming", friend, () => state.respond(friend.id, false))}
                />,
              ),
            )}
          </ul>
        </Block>
      )}

      <section className="seccion" aria-labelledby="amigos-add">
        <h3 id="amigos-add">Añadir amigo</h3>
        {empty &&
          (loading ? (
            <div className="amigos-intro-esqueleto" aria-hidden="true" />
          ) : (
            <p className="nota">
              Añade a un amigo con su código y verás qué días reserva la semana que viene.
            </p>
          ))}
        <AddFriend ownCode={profile?.friend_code ?? null} onSend={state.sendRequest} onNote={showNote} />
      </section>

      <YourCode code={profile?.friend_code ?? null} loading={loading} onNote={showNote} />

      {accepted.length > 0 && (
        <Block title="Tus amigos" titleId="amigos-tus" error={errorFor("friend")}>
          <ul className="amigos-lista">
            {accepted.map((friend) =>
              row(
                friend,
                <RemoveButton
                  alias={friend.alias}
                  disabled={pending === friend.id}
                  onConfirm={() => void run("friend", friend, () => state.remove(friend.id))}
                />,
              ),
            )}
          </ul>
        </Block>
      )}

      {outgoing.length > 0 && (
        <Block title="Enviadas" titleId="amigos-enviadas" error={errorFor("outgoing")}>
          <ul className="amigos-lista">
            {outgoing.map((friend) =>
              row(
                friend,
                <WithdrawButton
                  alias={friend.alias}
                  disabled={pending === friend.id}
                  onWithdraw={() => void run("outgoing", friend, () => state.remove(friend.id))}
                />,
              ),
            )}
          </ul>
        </Block>
      )}
    </>
  );
}
