import { useEffect, useId, useRef, useState } from "react";
import type { FriendsState } from "../api/useFriends";
import { ErrorBanner } from "./ErrorBanner";
import { FriendsPanel } from "./FriendsPanel";
import { FriendsProfile } from "./FriendsProfile";
import { FriendsTabs, panelDomId, tabDomId } from "./FriendsTabs";
import { Bell, Close } from "./icons";

type TabId = "friends" | "profile";

/**
 * Where friends are managed, as a native <dialog> like the maqueta: the
 * browser traps the focus, closes on Escape and returns the focus to the
 * trigger, and the hidden tab's panel stays in the DOM with `hidden`.
 */
export function FriendsDialog({ state, onClose }: { state: FriendsState; onClose: () => void }) {
  const { friends, notice } = state;
  const titleId = useId();
  const prefix = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  // Closing on a backdrop click would also fire after a drag that began inside.
  const pressedBackdrop = useRef(false);
  const [tab, setTab] = useState<TabId>("friends");
  // The first panel is just there; only a switch the user asks for cross-fades.
  const [switched, setSwitched] = useState(false);

  const incoming = friends.filter((friend) => friend.relation === "incoming").length;

  useEffect(() => {
    const trigger = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const node = dialog.current;
    if (node && !node.open) node.showModal();
    // Land on the dialog itself so its title is read on open; Tab then walks
    // the header, the tabs and the visible panel, trapped by the modal.
    node?.focus({ preventScroll: true });
    return () => {
      if (node?.open) node.close();
      // Unmounting a modal dialog drops the focus to <body> instead of back
      // to its trigger, so put it back explicitly (deleting the account
      // unmounts the trigger too, and focusing that is a harmless no-op).
      trigger?.focus({ preventScroll: true });
    };
  }, []);

  const select = (id: string) => {
    setSwitched(true);
    setTab(id as TabId);
  };

  const focusDialog = () => dialog.current?.focus({ preventScroll: true });

  return (
    <dialog
      className="dialogo amigos-dialogo"
      aria-labelledby={titleId}
      tabIndex={-1}
      ref={dialog}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onMouseDown={(event) => {
        pressedBackdrop.current = event.target === event.currentTarget;
      }}
      onClick={(event) => {
        if (pressedBackdrop.current && event.target === event.currentTarget) onClose();
        pressedBackdrop.current = false;
      }}
    >
      <div className="dialogo__cabeza">
        <h2 id={titleId}>Amigos</h2>
        <button className="cerrar" type="button" aria-label="Cerrar" onClick={onClose}>
          <Close />
        </button>
      </div>
      <FriendsTabs
        label="Secciones de amigos"
        prefix={prefix}
        value={tab}
        onChange={select}
        tabs={[
          {
            id: "friends",
            label: "Amigos",
            badge: incoming,
            badgeLabel: `${incoming} ${incoming === 1 ? "solicitud pendiente" : "solicitudes pendientes"}`,
          },
          { id: "profile", label: "Mi perfil" },
        ]}
      />

      {(state.error || notice) && (
        <div className="amigos-avisos">
          <ErrorBanner message={state.error} />
          {/* Mounted even when empty so the screen reader has a region to watch;
              the app-level one stays quiet while this dialog is open. */}
          <div role="status">
            {notice && (
              <p className="aviso amigos-aviso-vivo" key={notice.id}>
                <Bell size={14} />
                <span>{notice.text}</span>
              </p>
            )}
          </div>
        </div>
      )}

      <div
        className={`dialogo__cuerpo${switched ? " amigos-panel-cambiado" : ""}`}
        role="tabpanel"
        id={panelDomId(prefix, "friends")}
        aria-labelledby={tabDomId(prefix, "friends")}
        hidden={tab !== "friends"}
      >
        <FriendsPanel state={state} onFocusLost={focusDialog} />
      </div>
      <div
        className={`dialogo__cuerpo${switched ? " amigos-panel-cambiado" : ""}`}
        role="tabpanel"
        id={panelDomId(prefix, "profile")}
        aria-labelledby={tabDomId(prefix, "profile")}
        hidden={tab !== "profile"}
      >
        <FriendsProfile state={state} />
      </div>
    </dialog>
  );
}
