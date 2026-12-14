const ADVICE = {
  expired: "The server restarted since this run began, so its progress was lost. Start the request again; anything already searched is cached, so it is quick.",
  network: "The server could not be reached. If it was idle it may still be waking up, which can take up to a minute. Try again shortly.",
  passcode: "This demo needs a passcode. Enter the right one at the top of the page and try again.",
  rate_limit: "Too many runs in a short time. Wait a minute and try again.",
  llm_budget: "The model spend limit for this project has been reached, so no further runs are possible.",
  out_of_scope: "Enter a real job title and a place, for example \"Data Analyst\" in \"Bangalore\". This tool does not answer other questions.",
  agent_error: "The agent could not finish this request. Try rewording it or choosing a different location.",
  invalid_request: "Check the role and location fields and try again.",
};

export default function ErrorNotice({ error, onReset }) {
  return (
    <section role="alert" className="max-w-2xl rounded-lg border border-low bg-low-soft p-6">
      <h2 className="text-2xl font-semibold text-low">This run stopped</h2>
      <p className="mt-2">{error.message}</p>
      {ADVICE[error.code] && <p className="mt-2 text-slate">{ADVICE[error.code]}</p>}
      <button onClick={onReset} className="mt-5 rounded-full bg-ink text-white px-5 py-2.5 font-medium">
        Start again
      </button>
    </section>
  );
}
