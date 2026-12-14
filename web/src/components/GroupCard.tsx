import type { ReactNode } from "react";
import type { GroupMember } from "../api";
import type { NotGoingReason } from "../api/types";
import { attendance, nameMembers, type GroupState } from "../group";
import { Avatar } from "./Avatar";
import { SavedMark, type SaveState } from "./SavedMark";

const MAX_AVATARS = 3;

/** The leader reads the reasons in this order, and then who cannot book. */
const REASONS: (NotGoingReason | null)[] = ["full", "opted_out"];
const rank = (reason: NotGoingReason | null) => {
  const at = REASONS.indexOf(reason);
  return at < 0 ? REASONS.length : at;
};

interface Props {
  state: GroupState;
  /** Group hours the user has no room for. */
  noRoom: string[];
  label: (code: string) => string;
  shortLabel: (code: string) => string;
  /** «lunes 21 a las 18:30». */
  spoken: (code: string) => string;
  isHoliday: (code: string) => boolean;
  busy: boolean;
  saveState: SaveState;
  onOpen: () => void;
  onPickHour: () => void;
  onRemoveHour: (code: string) => void;
  onPlanB: (code: string) => void;
  onRemovePlanB: (code: string) => void;
  onJoin: (code: string) => void;
  onSeeHours: () => void;
}

function Row({ people, out, children }: { people: GroupMember[]; out?: boolean; children: ReactNode }) {
  return (
    <li>
      {people.length > 0 && (
        <span className="amigos-avatares">
          {people.slice(0, MAX_AVATARS).map((member) => (
            <Avatar
              key={member.id}
              name={member.alias}
              src={member.avatar}
              size={24}
              className={out ? "avatar--fuera" : undefined}
            />
          ))}
        </span>
      )}
      {children}
    </li>
  );
}

/**
 * The group's hours in the side panel: who goes to each one and, for the
 * leader, what to change. People are managed in the dialog's «Grupo» tab.
 */
export function GroupCard({
  state,
  noRoom,
  label,
  shortLabel,
  spoken,
  isHoliday,
  busy,
  saveState,
  onOpen,
  onPickHour,
  onRemoveHour,
  onPlanB,
  onRemovePlanB,
  onJoin,
  onSeeHours,
}: Props) {
  const { group } = state;
  if (!group) return null;
  const { is_leader: leads, leader_alias: leader, hours, members } = group;
  const pending = group.invitations?.length ?? 0;
  const some = hours.length > 0;

  const people = (hour: (typeof hours)[number]) => {
    const { known, mine, going, others } = attendance(state, hour, noRoom);
    if (!known) return null;
    const me = members.filter((member) => member.is_me);
    const link = (text: string, run: () => void) => (
      <button
        className="cola__plan"
        type="button"
        disabled={busy}
        onClick={run}
        aria-label={`${text}: ${spoken(hour.group_code)}`}
      >
        {text}
      </button>
    );
    return (
      <ul className="grupo-gente">
        <Row people={going}>
          <span className="nota">
            <strong>
              Apuntados {going.length} de {members.length}
            </strong>
            {going.length > 0 && `: ${nameMembers(going)}`}
          </span>
        </Row>
        {mine && (
          <Row people={me} out>
            <span className="nota">
              {mine === "opted_out"
                ? "Tú: te has quitado"
                : mine === "full"
                  ? `Tú: sin sitio, ya tienes ${group.max_hours} horas`
                  : "Tú: no podrás reservar hasta que cambies tu contraseña de la UPV"}
            </span>
            {mine === "opted_out" && link("Apuntarme", () => onJoin(hour.group_code))}
            {mine === "full" && link("Ver tus horas", onSeeHours)}
          </Row>
        )}
        {leads
          ? [...others].sort((a, b) => rank(a.reason) - rank(b.reason)).map(({ member, reason }) => (
              <Row key={member.id} people={[member]} out>
                <span className="nota">
                  {member.alias}:{" "}
                  {reason === "full"
                    ? `sin sitio, ya tiene ${group.max_hours} horas`
                    : reason === "opted_out"
                      ? "se ha quitado"
                      : "no podrá reservar"}
                </span>
              </Row>
            ))
          : others.length > 0 && (
              <Row people={others.map(({ member }) => member)} out>
                <span className="nota">
                  No {others.length === 1 ? "va" : "van"}: {nameMembers(others.map(({ member }) => member))}
                </span>
              </Row>
            )}
      </ul>
    );
  };

  return (
    <section className="tarjeta" aria-labelledby="t-grupo">
      <div className="grupo-cabeza">
        <div>
          <h2 id="t-grupo" tabIndex={-1}>
            {group.name}
          </h2>
          <p className="nota">
            {leads ? "Tu grupo" : `Grupo de ${leader}`} · {members.length}{" "}
            {members.length === 1 ? "persona" : "personas"}
            {pending > 0 && ` · ${pending} ${pending === 1 ? "invitación pendiente" : "invitaciones pendientes"}`}
          </p>
          <SavedMark state={saveState} />
        </div>
        <button
          className="boton boton--secundario"
          type="button"
          onClick={onOpen}
          aria-label={`${leads ? "Gestionar" : "Ver"} el grupo ${group.name}`}
        >
          {leads ? "Gestionar" : "Ver grupo"}
        </button>
      </div>

      {some && (
        <ul className="grupo-horas">
          {hours.map((hour) => {
            const code = hour.group_code;
            const closed = isHoliday(code);
            const plan = hour.alternatives[0];
            return (
              <li key={code}>
                <div className="grupo-hora">
                  <strong>{label(code)}</strong>
                  {leads && (
                    <button
                      className="boton boton--secundario"
                      type="button"
                      disabled={busy}
                      onClick={() => onRemoveHour(code)}
                      aria-label={`Quitar del grupo ${label(code)}`}
                    >
                      Quitar
                    </button>
                  )}
                </div>
                {closed ? (
                  <span className="nota cola__festivo">Festivo: no se puede reservar</span>
                ) : (
                  (plan || leads) && (
                    <span className="grupo-plan">
                      {plan && <span className="nota">Si está llena: {shortLabel(plan)}</span>}
                      {leads && (
                        <button
                          className="cola__plan"
                          type="button"
                          disabled={busy}
                          onClick={() => (plan ? onRemovePlanB : onPlanB)(code)}
                          aria-label={
                            plan
                              ? `Quitar el plan B del grupo: ${spoken(plan)}`
                              : `Añadir plan B del grupo a ${label(code)}`
                          }
                        >
                          {plan ? "Quitar plan B" : "Añadir plan B"}
                        </button>
                      )}
                    </span>
                  )
                )}
                {!closed && people(hour)}
              </li>
            );
          })}
        </ul>
      )}

      <div className="grupo-acciones">
        {!some && (
          <p className="vacio">
            {leads
              ? "El grupo aún no tiene horas. La que elijas entra en la lista de todos."
              : `${leader} aún no ha elegido ninguna hora para el grupo.`}
          </p>
        )}
        {leads &&
          (hours.length < group.max_hours ? (
            <button
              className={`boton${some ? " boton--secundario" : ""}`}
              type="button"
              disabled={busy}
              onClick={onPickHour}
            >
              Elegir hora para el grupo
            </button>
          ) : (
            <p className="nota">
              El grupo ya tiene {group.max_hours} horas, el máximo de la UPV. Quita una para elegir otra.
            </p>
          ))}
        {some && (
          <p className="nota">
            Se repiten cada semana hasta que {leads ? "las quites" : `${leader} las quite`}. Cada uno reserva
            con su cuenta: si una hora se llena, puede que no entréis todos.
          </p>
        )}
      </div>
    </section>
  );
}
