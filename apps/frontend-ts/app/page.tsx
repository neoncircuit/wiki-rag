/**
 * Placeholder home page. Console features arrive in a later sprint.
 *
 * @returns Dashboard placeholder for the Wiki RAG frontend.
 */
export default function HomePage(): React.JSX.Element {
  return (
    <>
      <p className="page-kicker">Overview</p>
      <h1 className="page-title">Wiki RAG</h1>
      <div className="prose">
        <p>
          This shell is the operations console for wiki knowledge work. Registration, indexing,
          query, and evaluation arrive in a later sprint.
        </p>
        <p>
          Use the status panel below to confirm that the backend health endpoint is reachable
          before those workflows are added.
        </p>
      </div>
    </>
  );
}
