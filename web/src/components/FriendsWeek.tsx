import { useId, useMemo, useState } from "react";
import type { Booking, Day, Friend } from "../api";
import {
  buildFriendRows,
  formatTime,
  hasBookings,
  type FriendRow,
  type Range,
} from "../friendsWeek";
import { Avatar } from "./Avatar";
import { Chevron } from "./icons";

const STORAGE_KEY = "upv-auto-friends-open";
const MAX_AVATARS = 3;

// Column headers (maqueta texto 12), and the day names a screen reader gets.
const COLUMNS = [
  { short: "Lun", name: "lunes" },
  { short: "Mar", name: "martes" },
  { short: "Mié", name: "miércoles" },
  { short: "Jue", name: "jueves" },
  { short: "Vie", name: "viernes" },
] as const;

function readOpen(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) !== "0";
  } catch {
    return true;
  }
}

function writeOpen(open: boolean) {
  try {
    localStorage.setItem(STORAGE_KEY, open ? "1" : "0");
  } catch {
    // Private mode or blocked storage: the choice just is not remembered.
  }
}

/** Whether two ranges on the same weekday overlap. */
function overlaps(range: Range, mine: Range[]): boolean {
  return mine.some((own) => range.start < own.end && own.start < range.end);
}

/**
 * Where the user's accepted friends have booked next week, one row each, as
 * a table (maqueta): weekday columns Lun…Vie, each hour a tramo, and the
 * hours that coincide with the user's own queue in red. Read-only: friends
 * are managed in `FriendsDialog`. Renders nothing until there is a friend.
 * The card folds and unfolds; the header shows at most MAX_AVATARS avatars.
 */
export function FriendsWeek({
  friends,
  days,
  bookings,
}: {
  friends: Friend[];
  days: Day[];
  bookings: Booking[];
}) {
  const [open, setOpen] = useState(readOpen);
  const bodyId = useId();

  const rows = useMemo(() => buildFriendRows(friends, days), [friends, days]);
  // My own queue as a row, so each friend's tramo can be marked when it
  // overlaps one of my hours (alternatives are a fallback, not a plan).
  const mine = useMemo(
    () =>
      buildFriendRows(
        [
          {
            id: "yo",
            alias: "Tú",
            relation: "friend",
            group_codes: bookings.map((booking) => booking.group_code),
            avatar: null,
          },
        ],
        days,
      )[0]?.cells ?? [],
    [bookings, days],
  );

  if (rows.length === 0) return null;

  const booked = rows.filter(hasBookings);
  const shown = (booked.length > 0 ? booked : rows).slice(0, MAX_AVATARS);
  const hidden = (booked.length > 0 ? booked : rows).length - shown.length;

  const toggle = () => {
    writeOpen(!open);
    setOpen(!open);
  };

  return (
    <section className="tarjeta amigos-semana-tarjeta" aria-labelledby="t-amigos-semana">
      <button
        className="amigos-cabeza"
        type="button"
        onClick={toggle}
        aria-expanded={open}
        aria-controls={bodyId}
      >
        <span className="amigos-avatares">
          {shown.map((row: FriendRow) => (
            <Avatar key={row.id} name={row.alias} src={row.avatar} />
          ))}
          {hidden > 0 && (
            <span className="avatar amigos-mas" aria-hidden="true">
              +{hidden}
            </span>
          )}
        </span>
        <span className="amigos-titulo" id="t-amigos-semana">
          Tus amigos la semana que viene
        </span>
        <span className="amigos-chevron" aria-hidden="true">
          <Chevron />
        </span>
      </button>

      <div id={bodyId} hidden={!open}>
        <table className="amigos-semana">
          <caption className="oculto-lector">Horas de tus amigos la semana que viene</caption>
          <thead>
            <tr>
              {COLUMNS.map((column) => (
                <th key={column.name} scope="col">
                  {column.short}
                </th>
              ))}
              {/* Takes the leftover width, so the days stay close together. */}
              <td className="amigos-semana__resto" aria-hidden="true" />
            </tr>
          </thead>
          {/* T50: each friend is a row group, the full name on its own line
              above their hours, so the five days share the whole width. */}
          {rows.map((row) => (
            <tbody key={row.id} className="amigos-semana__amigo">
              <tr>
                <th scope="rowgroup" colSpan={COLUMNS.length + 1}>
                  <span className="persona">
                    <Avatar name={row.alias} src={row.avatar} />
                    <span className="persona-alias">{row.alias}</span>
                  </span>
                </th>
              </tr>
              {hasBookings(row) && (
                <tr>
                  {row.cells.map((ranges, weekday) => (
                    <td key={COLUMNS[weekday].name}>
                      {ranges.map((range) => {
                        const coincides = overlaps(range, mine[weekday] ?? []);
                        return (
                          <span
                            className={`tramo nota${coincides ? " tramo--coincide" : ""}`}
                            role="img"
                            key={range.start}
                            title={coincides ? "Coincidís" : undefined}
                            aria-label={`${row.alias}, ${COLUMNS[weekday].name}, de ${formatTime(range.start)} a ${formatTime(range.end)}${coincides ? ", coincidís" : ""}`}
                          >
                            {formatTime(range.start)}
                          </span>
                        );
                      })}
                    </td>
                  ))}
                  <td aria-hidden="true" />
                </tr>
              )}
            </tbody>
          ))}
        </table>
        <p className="nota">En rojo, las horas en las que coincidís.</p>
      </div>
    </section>
  );
}
