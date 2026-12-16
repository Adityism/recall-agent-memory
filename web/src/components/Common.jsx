import React from "react";
import { useRef, useEffect } from "react";
import { X, CircleCheck, TriangleAlert, ArrowRight } from "lucide-react";
import { cap } from "../lib/format.js";

function Icon({ title, children, onClick, extra = "", ...props }) {
  return (
    <button
      className={"icon " + extra}
      title={title}
      aria-label={title}
      onClick={onClick}
      {...props}
    >
      {children}
    </button>
  );
}
function Modal({ title, close, children }) {
  const box = useRef();
  useEffect(() => {
    const el = box.current;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={box}
      aria-label={title}
      onCancel={close}
      onClick={(e) => e.target === box.current && close()}
    >
      <div className="dialog-inner">
        <div className="row spread">
          <h2>{title}</h2>
          <Icon title="Close" onClick={close}>
            <X />
          </Icon>
        </div>
        {children}
      </div>
    </dialog>
  );
}
function Login({ submit, error, busy, publicDemo, startDemo }) {
  return (
    <div className="login">
      <form
        className="card stack"
        onSubmit={(e) => {
          e.preventDefault();
          submit(e.target.key.value);
        }}
      >
        <Brand />
        <div>
          <h1>Open your workspace</h1>
          <p>
            Explore how an assistant remembers preferences and checks changing
            policies.
          </p>
        </div>
        {publicDemo ? <>
          <p>Try the full app with fictional workplace policies. Your demo session is temporary and private to this browser. Do not enter personal or confidential information.</p>
          {error && <p role="alert">{error}</p>}
          <button type="button" className="primary" disabled={busy} onClick={startDemo}>
            Launch demo <ArrowRight />
          </button>
        </> : <>
        <label>
          Access key
          <input
            type="password"
            name="key"
            autoComplete="current-password"
            required
            placeholder="Enter your workspace key"
          />
        </label>
        <small>
          Running the demo? Paste the local access key printed in your terminal.
        </small>
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>
          Sign in <ArrowRight />
        </button>
        </>}
      </form>
    </div>
  );
}
function Brand() {
  return (
    <div className="brand row">
      <img alt="" src="/mark.svg" />
      Recall
    </div>
  );
}
function Status({ run: r }) {
  const good = r.check === "verified";
  return (
    <span className={"badge " + (good ? "green" : "amber")}>
      {good ? <CircleCheck /> : <TriangleAlert />}
      {good ? "Verified" : cap((r.check || r.state).replaceAll("_", " "))}
    </span>
  );
}

export { Icon, Modal, Login, Brand, Status };
