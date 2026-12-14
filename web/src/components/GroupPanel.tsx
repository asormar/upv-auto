import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import {
  cancelGroupInvitation,
  createGroup,
  deleteGroup,
  inviteToGroup,
  leaveGroup,
  removeGroupMember,
  respondGroupInvitation,
  type Group,
  type GroupInvitation,
} from "../api";
import type { FriendsState } from "../api/useFriends";
import type { GroupStore } from "../api/useGroup";
import { GROUP_NAME_MESSAGE } from "../api/mensajes";
import { messageOf } from "../friendsMessages";
import { joinNames, type GroupState } from "../group";
import { Avatar } from "./Avatar";
import { ErrorBanner } from "./ErrorBanner";
import { RemoveButton } from "./FriendRow";

const NOTICE_MS = 6000;
const NAME_MAX = 24;

interface Props {
  store: GroupStore;
  friends: FriendsState;
  /** «Lun 21 · 18:30» for a group code. */
  shortLabel: (code: string) => string;
  onAddFriend: () => void;
  onPickHour: () => void;
  onSeeHours: () => void;
  /** The user left the group or deleted it: the dialog closes and the page says so. */
  onGroupLeft: (body: ReactNode) => void;
  /** Brings a notice at the top of the panel into view. */
  onScrollTop: () => void;
  /** A row's buttons disappear once it is answered, taking the focus along. */
  onFocusLost: () => void;
}

/** One request at a time: `key` names the button that waits, `section` where its error goes. */
interface Request {
  key: string;
  section: string;
  operation: () => Promise<void>;
  done: (fresh: GroupState | null) => void;
  explain?: (cause: unknown) => string | null;
}

function Person({ alias, avatar, note }: { alias: string; avatar: string | null; note?: string }) {
  return (
    <span className="persona">
      <Avatar name={alias} src={avatar} size={32} />
      <span className="persona__datos">
        <span className="persona__alias" title={alias}>
          {alias}
        </span>
        {note && <span className="nota">{note}</span>}
      </span>
    </span>
  );
}

/** What the invitation's answer did to the user's list. */
function acceptedText(invitation: GroupInvitation, fresh: GroupState | null): string {
  const welcome = `Ya estás en «${invitation.group_name}».`;
  const total = fresh?.group?.hours.length;
  if (total === undefined) return welcome;
  if (total === 0) return `${welcome} Cuando ${invitation.leader_alias} elija una hora, entrará en tu lista.`;
  const entered = fresh?.entered ?? 0;
  if (entered === total) {
    return `${welcome} ${total === 1 ? "Su hora ya está" : `Sus ${total} horas ya están`} en tu lista del sábado.`;
  }
  const max = fresh?.group?.max_hours;
  const part =
    entered > 0
      ? `${entered === 1 ? "Ha entrado" : "Han entrado"} ${entered} de sus ${total} horas en tu lista`
      : total === 1
        ? "Su hora no ha entrado en tu lista"
        : `Ninguna de sus ${total} horas ha entrado en tu lista`;
  return `${welcome} ${part}: no hay más sitio en tus ${max}.`;
}

/**
 * The dialog's «Grupo» tab: the people. Answer an invitation, create a group,
 * invite and remove members, leave. The group's hours are in the page's card.
 */
export function GroupPanel({
  store,
  friends,
  shortLabel,
  onAddFriend,
  onPickHour,
  onSeeHours,
  onGroupLeft,
  onScrollTop,
  onFocusLost,
}: Props) {
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<{ section: string; message: string } | null>(null);
  const [notice, setNotice] = useState<{ id: number; text: string } | null>(null);
  const noticeId = useRef(0);

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(null), NOTICE_MS);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const say = (text: string) => setNotice({ id: ++noticeId.current, text });
  const errorIn = (section: string) => (
    <ErrorBanner message={error?.section === section ? error.message : null} />
  );

  const run = async ({ key, section, operation, done, explain }: Request) => {
    if (pending) return;
    setPending(key);
    setError(null);
    try {
      const { fresh } = await store.write(operation);
      done(await fresh);
    } catch (cause) {
      setError({ section, message: explain?.(cause) ?? messageOf(cause) });
    } finally {
      setPending(null);
      window.setTimeout(() => {
        if (document.activeElement === document.body) onFocusLost();
      }, 100);
    }
  };

  const state = store.state;
  if (!state) return null;
  const { group, invitations } = state;

  return (
    <>
      {notice && (
        <p className="aviso aviso--exito" role="status" key={notice.id}>
          {notice.text}
        </p>
      )}
      {group ? (
        <>
          <CurrentGroup
            group={group}
            pending={pending}
            errorIn={errorIn}
            onPickHour={onPickHour}
            onSeeHours={onSeeHours}
            onInvite={(friend) =>
              void run({
                key: friend.friendship_id,
                section: "invitar",
                operation: () => inviteToGroup(friend.friendship_id),
                done: () => say(`Invitación enviada a ${friend.alias}. Sus horas no cambian hasta que acepte.`),
                explain: (cause) =>
                  (cause as { code?: string }).code === "user_in_other_group"
                    ? `${friend.alias} ya está en otro grupo. Solo se puede estar en uno.`
                    : null,
              })
            }
            onWithdraw={(invitation) =>
              void run({
                key: invitation.id,
                section: "enviadas",
                operation: () => cancelGroupInvitation(invitation.id),
                done: () => say(`Has retirado la invitación a ${invitation.alias}.`),
              })
            }
            onExpel={(member) =>
              void run({
                key: member.id,
                section: "miembros",
                operation: () => removeGroupMember(member.id),
                done: () => {
                  say(`${member.alias} ya no está en el grupo. Las horas del grupo salen de su lista.`);
                  onScrollTop();
                },
              })
            }
          />
          <LeaveGroup
            group={group}
            busy={pending === "salir"}
            error={errorIn("salir")}
            onAsk={() => setError(null)}
            onConfirm={() =>
              void run({
                key: "salir",
                section: "salir",
                operation: group.is_leader ? deleteGroup : leaveGroup,
                done: () =>
                  onGroupLeft(
                    group.is_leader ? (
                      <>
                        Has eliminado el grupo <strong>{group.name}</strong>.
                      </>
                    ) : (
                      <>
                        Has salido de <strong>{group.name}</strong>. Sus horas ya no están en tu lista.
                      </>
                    ),
                  ),
              })
            }
          />
        </>
      ) : invitations.length > 0 ? (
        invitations.map((invitation) => (
          <Invitation
            key={invitation.id}
            invitation={invitation}
            shortLabel={shortLabel}
            pending={pending}
            error={errorIn(invitation.id)}
            onAnswer={(accept) =>
              void run({
                key: `${accept ? "si" : "no"}-${invitation.id}`,
                section: invitation.id,
                operation: () => respondGroupInvitation(invitation.id, accept),
                done: (fresh) => {
                  say(accept ? acceptedText(invitation, fresh) : "Has rechazado la invitación.");
                  onScrollTop();
                },
              })
            }
          />
        ))
      ) : (
        <NewGroup
          noFriends={
            !friends.loading && !friends.error && !friends.friends.some((friend) => friend.relation === "friend")
          }
          busy={pending === "crear"}
          error={errorIn("crear")}
          onAddFriend={onAddFriend}
          onCreate={(name) =>
            void run({
              key: "crear",
              section: "crear",
              operation: () => createGroup(name),
              done: () => say("Grupo creado. Ahora invita a tus amigos."),
            })
          }
        />
      )}
    </>
  );
}

function NewGroup({
  noFriends,
  busy,
  error,
  onAddFriend,
  onCreate,
}: {
  noFriends: boolean;
  busy: boolean;
  error: ReactNode;
  onAddFriend: () => void;
  onCreate: (name: string) => void;
}) {
  const inputId = useId();
  const errorId = useId();
  const input = useRef<HTMLInputElement>(null);
  const [name, setName] = useState("");
  const [missing, setMissing] = useState(false);

  const intro = (
    <>
      <h3 id="grupo-crear">Crea un grupo</h3>
      <p>
        Elige una hora para todos y el sábado intentamos reservarla a cada uno con su cuenta de la UPV. Si se
        llena, puede que no entréis todos.
      </p>
    </>
  );

  if (noFriends) {
    return (
      <section className="seccion" aria-labelledby="grupo-crear">
        {intro}
        <p>El grupo se hace con tus amigos de upv-auto y aún no tienes ninguno.</p>
        <div>
          <button className="boton" type="button" onClick={onAddFriend}>
            Añadir amigo
          </button>
        </div>
      </section>
    );
  }

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    const trimmed = name.trim();
    setMissing(!trimmed);
    if (trimmed) onCreate(trimmed);
    else input.current?.focus();
  };

  return (
    <form className="seccion" onSubmit={submit} noValidate aria-labelledby="grupo-crear">
      {intro}
      <p>Quien lo crea lo lidera: invita y elige las horas. Solo puedes estar en un grupo.</p>
      <div className="campo">
        <label className="campo__etiqueta" htmlFor={inputId}>
          Nombre del grupo
        </label>
        <div className="fila amigos-campo-fila">
          <input
            ref={input}
            id={inputId}
            className="campo__control"
            type="text"
            maxLength={NAME_MAX}
            autoComplete="off"
            value={name}
            aria-invalid={missing || undefined}
            aria-describedby={missing ? errorId : undefined}
            onChange={(event) => {
              setName(event.target.value);
              setMissing(false);
            }}
          />
          <button className="boton" type="submit" aria-busy={busy}>
            Crear grupo
          </button>
        </div>
        {missing && (
          <p className="campo__error" id={errorId} role="alert">
            {GROUP_NAME_MESSAGE}
          </p>
        )}
      </div>
      {error}
    </form>
  );
}

/** Accepting lets somebody else book with the user's account, so it says so first. */
function Invitation({
  invitation,
  shortLabel,
  pending,
  error,
  onAnswer,
}: {
  invitation: GroupInvitation;
  shortLabel: (code: string) => string;
  pending: string | null;
  error: ReactNode;
  onAnswer: (accept: boolean) => void;
}) {
  const id = useId();
  const { leader_alias: leader, hours, member_count: members } = invitation;
  return (
    <>
      <section className="seccion" aria-labelledby={`${id}-que`}>
        <h3 id={`${id}-que`} className="grupo-nombre">
          {leader} te invita a «{invitation.group_name}»
        </h3>
        <p>
          {leader} elige unas horas para el grupo y el sábado intentamos reservarlas a cada uno con su cuenta
          de la UPV.
        </p>
        <p>
          {hours.length > 0 ? (
            <>
              Ahora hay {hours.length} {hours.length === 1 ? "hora" : "horas"}:{" "}
              <strong>{joinNames(hours.map((hour) => shortLabel(hour.group_code)))}</strong>.
            </>
          ) : (
            "Aún no hay ninguna hora."
          )}{" "}
          Ya {members === 1 ? "está 1 persona" : `están ${members} personas`}.
        </p>
      </section>
      <section className="seccion" aria-labelledby={`${id}-permiso`}>
        <h3 id={`${id}-permiso`}>Si aceptas, das permiso para esto</h3>
        <ul className="grupo-permisos">
          <li>
            <strong>Las horas que elija {leader}, ahora o más adelante, entran solas en tu lista</strong> y se
            reservan con tu cuenta de la UPV.
          </li>
          <li>
            Cuentan dentro de tus 6 horas. Si ya tienes 6, no quitamos ninguna tuya: te avisamos de que no hay
            sitio.
          </li>
          <li>
            El grupo ve tu nombre, tu foto y si vas a cada hora. Tus otras horas solo las ven tus amigos.
          </li>
          <li>Si no vas, {leader} ve si te has quitado, si ya tienes 6 horas o si no podrás reservar.</li>
        </ul>
        <p>Puedes quitarte de una hora o salir del grupo cuando quieras.</p>
      </section>
      <div className="fila">
        <button
          className="boton"
          type="button"
          disabled={pending !== null}
          aria-busy={pending === `si-${invitation.id}`}
          onClick={() => onAnswer(true)}
          aria-label={`Aceptar la invitación de ${leader}`}
        >
          Aceptar
        </button>
        <button
          className="boton boton--secundario"
          type="button"
          disabled={pending !== null}
          aria-busy={pending === `no-${invitation.id}`}
          onClick={() => onAnswer(false)}
          aria-label={`Rechazar la invitación de ${leader}`}
        >
          Rechazar
        </button>
      </div>
      {error}
    </>
  );
}

function CurrentGroup({
  group,
  pending,
  errorIn,
  onPickHour,
  onSeeHours,
  onInvite,
  onWithdraw,
  onExpel,
}: {
  group: Group;
  pending: string | null;
  errorIn: (section: string) => ReactNode;
  onPickHour: () => void;
  onSeeHours: () => void;
  onInvite: (friend: NonNullable<Group["friends"]>[number]) => void;
  onWithdraw: (invitation: NonNullable<Group["invitations"]>[number]) => void;
  onExpel: (member: Group["members"][number]) => void;
}) {
  const leads = group.is_leader;
  const full = group.hours.length >= group.max_hours;
  const sent = group.invitations ?? [];
  // Somebody already in another group stays in the list: trying says why not.
  const free = (group.friends ?? []).filter(
    (friend) => friend.status === "can_invite" || friend.status === "in_other_group",
  );

  return (
    <>
      <section className="seccion">
        <h3 className="grupo-nombre">{group.name}</h3>
        <p>
          {leads
            ? "Tú invitas y eliges las horas."
            : `${group.leader_alias} invita y elige las horas. Entran solas en tu lista y puedes quitarte de la que no te venga bien.`}
        </p>
        {leads && (
          <div>
            <button
              className={`boton${group.hours.length > 0 ? " boton--secundario" : ""}`}
              type="button"
              onClick={full ? onSeeHours : onPickHour}
            >
              {full ? "Ver las horas del grupo" : "Elegir hora para el grupo"}
            </button>
          </div>
        )}
      </section>

      <section className="seccion" aria-labelledby="grupo-miembros">
        <h3 id="grupo-miembros">
          Miembros<span className="nota"> · {group.members.length}</span>
        </h3>
        <ul className="amigos-lista">
          {group.members.map((member) => (
            <li className="fila fila--persona" key={member.id}>
              <Person
                alias={member.alias}
                avatar={member.avatar}
                note={[member.is_me && "Tú", member.is_leader && "Líder"].filter(Boolean).join(" · ")}
              />
              {leads && !member.is_me && (
                <RemoveButton
                  verb="expulsar"
                  alias={member.alias}
                  disabled={pending === member.id}
                  onConfirm={() => onExpel(member)}
                />
              )}
            </li>
          ))}
        </ul>
        {errorIn("miembros")}
      </section>

      {leads && sent.length > 0 && (
        <section className="seccion" aria-labelledby="grupo-enviadas">
          <h3 id="grupo-enviadas">
            Invitaciones pendientes<span className="nota"> · {sent.length}</span>
          </h3>
          <ul className="amigos-lista">
            {sent.map((invitation) => (
              <li className="fila fila--persona" key={invitation.id}>
                <Person alias={invitation.alias} avatar={invitation.avatar} />
                <button
                  className="boton boton--secundario boton--peq"
                  type="button"
                  disabled={pending === invitation.id}
                  onClick={() => onWithdraw(invitation)}
                  aria-label={`Retirar la invitación a ${invitation.alias}`}
                >
                  Retirar
                </button>
              </li>
            ))}
          </ul>
          {errorIn("enviadas")}
        </section>
      )}

      {leads && (
        <section className="seccion" aria-labelledby="grupo-invitar">
          <h3 id="grupo-invitar">Invitar a tus amigos</h3>
          {free.length > 0 ? (
            <ul className="amigos-lista">
              {free.map((friend) => (
                <li className="fila fila--persona" key={friend.friendship_id}>
                  <Person alias={friend.alias} avatar={friend.avatar} />
                  <button
                    className="boton boton--secundario boton--peq"
                    type="button"
                    disabled={pending === friend.friendship_id}
                    onClick={() => onInvite(friend)}
                    aria-label={`Invitar a ${friend.alias}`}
                  >
                    Invitar
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="nota">
              No te quedan amigos por invitar. Añade a alguien en la pestaña «Amigos».
            </p>
          )}
          {errorIn("invitar")}
        </section>
      )}
    </>
  );
}

/** Leaving or, for the leader, ending the group: the first press only asks. */
function LeaveGroup({
  group,
  busy,
  error,
  onAsk,
  onConfirm,
}: {
  group: Group;
  busy: boolean;
  error: ReactNode;
  onAsk: () => void;
  onConfirm: () => void;
}) {
  const [asking, setAsking] = useState(false);
  const askButton = useRef<HTMLButtonElement>(null);
  const confirmButton = useRef<HTMLButtonElement>(null);
  const answered = useRef(false);
  const leads = group.is_leader;
  const title = leads ? "Eliminar el grupo" : "Salir del grupo";
  const n = group.hours.length;

  useEffect(() => {
    if (asking) {
      confirmButton.current?.focus();
      confirmButton.current?.scrollIntoView({ block: "nearest" });
    } else if (answered.current) {
      askButton.current?.focus();
    }
  }, [asking]);

  return (
    <section className="seccion peligro-zona" aria-labelledby="grupo-salir">
      <h3 id="grupo-salir">{title}</h3>
      {asking ? (
        <>
          <p className="aviso aviso--error" role="alert">
            {leads ? (
              <>
                Se eliminará <strong>{group.name}</strong> y sus horas saldrán de la lista de todos. Las que
                cada uno eligió por su cuenta se quedan. No se puede deshacer.
              </>
            ) : (
              <>
                Saldrás de <strong>{group.name}</strong>
                {n > 0 && ` y ${n === 1 ? "su hora saldrá" : `sus ${n} horas saldrán`} de tu lista`}. Para
                volver, {group.leader_alias} tendrá que invitarte otra vez.
              </>
            )}
          </p>
          <div className="fila">
            <button
              ref={confirmButton}
              className="boton boton--peligro"
              type="button"
              disabled={busy}
              aria-busy={busy}
              onClick={onConfirm}
            >
              {leads ? "Sí, eliminar el grupo" : "Sí, salir del grupo"}
            </button>
            <button
              className="boton boton--secundario"
              type="button"
              disabled={busy}
              onClick={() => {
                answered.current = true;
                setAsking(false);
                onAsk();
              }}
            >
              Cancelar
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="nota">
            {leads
              ? "Lideras el grupo: si te vas, se elimina para todos."
              : "Sus horas salen de tu lista. Las que elegiste tú se quedan."}
          </p>
          <div>
            <button
              ref={askButton}
              className="boton boton--secundario"
              type="button"
              onClick={() => {
                setAsking(true);
                onAsk();
              }}
            >
              {title}
            </button>
          </div>
        </>
      )}
      {error}
    </section>
  );
}
