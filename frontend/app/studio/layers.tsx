// A schematic of the default comparison, independent of any run or dataset.
const layers = [
  ["Clean", "Original PDFs", "var(--clean)"],
  ["Poisoned", "Mixed sources", "var(--poisoned)"],
  ["Protected", "Both checks on", "var(--protected)"],
] as const;

const outline = "M0 0H246L280 34V200H0Z";

function Sheet({ index }: { index: number }) {
  const ink = index === 2 ? "var(--white)" : "var(--print)";
  return (
    <g transform={`translate(0 ${index * 84})`}>
      <g transform="matrix(.93 .375 -.88 .45 190 12)">
        <g stroke="var(--ink)" strokeWidth="1.6" fill={layers[index][2]}>
          <path d={outline} />
          <path d="M246 0V34H280Z" fill="var(--paper)" />
        </g>
        <g fill={ink}>
          <path d="M23 22H54V53H23Z M65 23H165V34H65Z M65 42H120V48H65Z" />
          <path d="M23 73H257V76H23Z M23 91H219V96H23Z M23 106H250V111H23Z" />
          <path d="M23 149H245V154H23Z M23 164H118V169H23Z" />
        </g>
        <path
          d="M22 119H211V140H22Z"
          fill={index === 1 ? "var(--print)" : "var(--passage)"}
        />
        <path
          d="M28 127H100V132H28Z M106 127H150V132H106Z M156 127H203V132H156Z"
          fill={index === 1 ? "var(--white)" : "var(--print)"}
        />
      </g>
      <path d="M370 143L409 90H502" stroke="var(--ink)" fill="none" />
      <circle cx="370" cy="143" r="5" fill={ink} />
    </g>
  );
}

export function SourceLayers() {
  return (
    <figure className="source-layers" aria-label="Default comparison modes">
      <svg
        viewBox="0 0 504 392"
        preserveAspectRatio="none"
        aria-hidden="true"
        focusable="false"
      >
        <Sheet index={2} />
        <Sheet index={1} />
        <Sheet index={0} />
        <path
          d="M14 102V270M420.5 144V189M420.5 228V273"
          fill="none"
          stroke="var(--ink)"
          strokeDasharray="3 4"
        />
      </svg>
      <dl>
        {layers.map(([label, description]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{description}</dd>
          </div>
        ))}
      </dl>
    </figure>
  );
}
