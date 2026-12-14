import { useEffect, useId, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { deleteAccount } from "../api";
import type { FriendsState } from "../api/useFriends";
import { fileToAvatar } from "../avatarImage";
import { messageOf } from "../friendsMessages";
import { Avatar } from "./Avatar";
import { ErrorBanner } from "./ErrorBanner";
import { Refresh } from "./icons";

const NOTE_MS = 1500;
const ALIAS_MAX = 24;

function Spinner() {
  return (
    <span className="girando" aria-hidden="true">
      <Refresh size={14} />
    </span>
  );
}

/** What the user's friends see of them: a photo and an alias. Plus, at the end, leaving for good. */
export function FriendsProfile({
  state,
  groups,
  leadsGroup,
}: {
  state: FriendsState;
  /** Groups exist for this user, so there is somebody else who sees the profile. */
  groups: boolean;
  /** Deleting the account takes their group with it. */
  leadsGroup: boolean;
}) {
  const { profile } = state;
  const aliasId = useId();

  const [aliasDraft, setAliasDraft] = useState<string | null>(null);
  const [aliasBusy, setAliasBusy] = useState(false);
  const [aliasError, setAliasError] = useState<string | null>(null);
  const [aliasSaved, setAliasSaved] = useState(false);

  const [photoBusy, setPhotoBusy] = useState(false);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const [photoNote, setPhotoNote] = useState<"saved" | "removed" | null>(null);
  const pickButton = useRef<HTMLButtonElement>(null);
  const pickInput = useRef<HTMLInputElement>(null);

  const [confirmingAccount, setConfirmingAccount] = useState(false);
  const [accountBusy, setAccountBusy] = useState(false);
  const [accountError, setAccountError] = useState<string | null>(null);
  const deleteAccountButton = useRef<HTMLButtonElement>(null);
  const confirmAccountButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!aliasSaved) return;
    const timer = window.setTimeout(() => setAliasSaved(false), NOTE_MS);
    return () => window.clearTimeout(timer);
  }, [aliasSaved]);

  useEffect(() => {
    if (!photoNote) return;
    const timer = window.setTimeout(() => setPhotoNote(null), NOTE_MS);
    return () => window.clearTimeout(timer);
  }, [photoNote]);

  // Asking «¿de verdad?» puts the focus on its answer, as with a friend.
  useEffect(() => {
    if (confirmingAccount) confirmAccountButton.current?.focus();
  }, [confirmingAccount]);

  const aliasValue = aliasDraft ?? profile?.alias ?? "";
  const aliasChanged = aliasValue.trim() !== (profile?.alias ?? "");
  const profileNote = aliasSaved
    ? "Alias guardado"
    : photoNote === "saved"
      ? "Foto guardada"
      : photoNote === "removed"
        ? "Foto eliminada"
        : null;

  const saveAlias = async (event: FormEvent) => {
    event.preventDefault();
    setAliasBusy(true);
    setAliasError(null);
    try {
      await state.saveAlias(aliasValue);
      setAliasDraft(null);
      setAliasSaved(true);
    } catch (cause) {
      setAliasError(messageOf(cause));
    } finally {
      setAliasBusy(false);
    }
  };

  const changePhoto = async (avatar: File | null) => {
    setPhotoBusy(true);
    setPhotoError(null);
    setPhotoNote(null);
    try {
      await state.saveAvatar(avatar && (await fileToAvatar(avatar)));
      setPhotoNote(avatar ? "saved" : "removed");
    } catch (cause) {
      setPhotoError(messageOf(cause));
    } finally {
      setPhotoBusy(false);
      // "Eliminar foto" is disabled meanwhile and leaves once it worked: either
      // way the focus it held would be lost.
      pickButton.current?.focus();
    }
  };

  const onPick = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.currentTarget.files?.[0];
    // Cleared right away, or picking the same file again would not fire `change`.
    event.currentTarget.value = "";
    if (file) void changePhoto(file);
  };

  const removeAccount = async () => {
    setAccountBusy(true);
    setAccountError(null);
    try {
      // deleteAccount() also signs out: AuthGate swaps the whole app for the
      // sign-in screen, dialog included, so there is nothing left to close.
      await deleteAccount();
    } catch (cause) {
      setAccountError(messageOf(cause));
      setAccountBusy(false);
    }
  };

  const cancelAccountRemoval = () => {
    setConfirmingAccount(false);
    setAccountError(null);
    deleteAccountButton.current?.focus();
  };

  return (
    <>
      {profileNote && (
        <p className="aviso aviso--exito" role="status">
          {profileNote}
        </p>
      )}

      <section className="seccion" aria-labelledby="perfil-foto">
        <h3 id="perfil-foto">Tu foto</h3>
        <div className="fila">
          <Avatar name={profile?.alias ?? ""} src={profile?.avatar} size={64} className="avatar--grande" />
          {/* The picker is the hidden input; this is the control people reach. */}
          <button
            ref={pickButton}
            className="boton boton--secundario boton--peq"
            type="button"
            disabled={!profile}
            aria-busy={photoBusy}
            aria-label="Cambiar foto de perfil"
            onClick={() => !photoBusy && pickInput.current?.click()}
          >
            {photoBusy && <Spinner />}
            Cambiar foto
          </button>
          <input
            ref={pickInput}
            className="oculto-lector"
            type="file"
            accept="image/*"
            tabIndex={-1}
            aria-hidden="true"
            onChange={onPick}
          />
          {profile?.avatar && (
            <button
              className="boton boton--secundario boton--peq"
              type="button"
              disabled={photoBusy}
              onClick={() => void changePhoto(null)}
            >
              Eliminar foto
            </button>
          )}
        </div>
        <ErrorBanner message={photoError} />
      </section>

      <form className="seccion campo" onSubmit={saveAlias}>
        <label className="campo__etiqueta" htmlFor={aliasId}>
          <h3>Tu alias</h3>
        </label>
        <div className="fila amigos-campo-fila">
          <input
            id={aliasId}
            className="campo__control"
            type="text"
            maxLength={ALIAS_MAX}
            autoComplete="nickname"
            required
            disabled={!profile}
            value={aliasValue}
            onChange={(event) => {
              setAliasDraft(event.target.value);
              setAliasSaved(false);
            }}
          />
          <button
            className="boton"
            type="submit"
            disabled={aliasBusy || !aliasChanged || aliasValue.trim() === ""}
            aria-busy={aliasBusy}
          >
            {aliasBusy && <Spinner />}
            Guardar
          </button>
        </div>
        <p className="nota">
          {groups ? "Tus amigos y tu grupo ven tu foto y tu alias." : "Tus amigos ven tu foto y tu alias."}
        </p>
        <ErrorBanner message={aliasError} />
      </form>

      <section className="seccion peligro-zona" aria-labelledby="perfil-cuenta">
        <h3 id="perfil-cuenta">Eliminar mi cuenta</h3>
        {confirmingAccount ? (
          <>
            <p className="aviso aviso--error" role="alert">
              Se borrarán tu cuenta, tus credenciales de la UPV, tus horas y tus amigos. No se puede
              deshacer.
            </p>
            <div className="fila">
              <button
                ref={confirmAccountButton}
                className="boton boton--peligro"
                type="button"
                disabled={accountBusy}
                aria-busy={accountBusy}
                onClick={() => void removeAccount()}
              >
                {accountBusy && <Spinner />}
                Sí, eliminar mi cuenta
              </button>
              <button
                className="boton boton--secundario"
                type="button"
                disabled={accountBusy}
                onClick={cancelAccountRemoval}
              >
                Cancelar
              </button>
            </div>
          </>
        ) : (
          <>
            <p className="nota">
              Borra tu cuenta y todo lo que guardamos de ti.
              {leadsGroup && " Lideras un grupo: también se elimina para todos."}
            </p>
            <div>
              <button
                ref={deleteAccountButton}
                className="boton boton--secundario"
                type="button"
                disabled={!profile}
                onClick={() => setConfirmingAccount(true)}
              >
                Eliminar mi cuenta
              </button>
            </div>
          </>
        )}
        <ErrorBanner message={accountError} />
      </section>
    </>
  );
}
