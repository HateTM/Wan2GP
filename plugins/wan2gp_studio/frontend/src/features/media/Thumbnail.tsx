import { useState } from "react";
import { apiUrl } from "../../api/client";

export function Thumbnail({ id }: { id: string }) {
  const [failed, setFailed] = useState(false);
  if (failed) {
    return (
      <button className="btn btn-quiet thumb-retry" type="button" onClick={() => setFailed(false)}>
        Preview unavailable · Retry
      </button>
    );
  }
  return (
    <img
      src={apiUrl(`media/${encodeURIComponent(id)}/thumbnail`)}
      alt=""
      loading="lazy"
      onError={() => setFailed(true)}
    />
  );
}
