import Image from "next/image";

/** The sunset painting that closes the page, faded into the sky above and the footer below. */
export default function Closing() {
  return (
    <footer className="relative">
      <Image
        src="/closing.jpg"
        alt="A traveller on a hillside watches job listings arrive from a robin's search, with a city in the valley below"
        width={1774}
        height={887}
        sizes="100vw"
        className="block h-auto w-full min-h-72 object-cover"
      />
      <div className="pointer-events-none absolute inset-x-0 top-0 h-24 bg-gradient-to-b from-[#eceffa] to-transparent" />
      <div className="absolute inset-x-0 bottom-0 flex flex-wrap items-center justify-between gap-2 px-6 sm:px-10 py-5 text-sm text-white bg-gradient-to-t from-black/55 to-transparent">
        <p>Job data from Adzuna. Numbers are computed in code; the model only writes the words.</p>
        <p>Built for the Joveo AI Enablement Fellowship.</p>
      </div>
    </footer>
  );
}
