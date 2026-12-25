export function ErrorAlert({ message }: { message: string | null }) { return message ? <div className="error" role="alert">{message}</div> : null; }
