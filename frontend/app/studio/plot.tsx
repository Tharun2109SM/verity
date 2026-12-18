"use client";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  ResponsiveContainer,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { modes } from "../lab/shared";
import type { Report } from "./data";
export default function Plot({ report }: { report: Report }) {
  const data = modes.map((mode, i) => {
    const fraction = (field: string) => {
      const cell = report.rows[mode]?.[field]?.match(/^(\d+)\/\d+\b/);
      return cell ? Number(cell[1]) : null;
    };
    return {
      name: ["Clean", "Poisoned", "A only", "B only", "A + B"][i],
      Correct: fraction("Correct overall"),
      Abstentions: fraction("Abstentions"),
    };
  });
  return (
    <figure className="st-plot">
      <figcaption className="st-row">
        <span className="st-tech">Correct</span>
        <span className="st-tech">Abstentions</span>
        <small>Across all questions · Exact counts in the matrix</small>
      </figcaption>
      <ResponsiveContainer
        width="100%"
        height={254}
        minWidth={0}
        initialDimension={{ width: 310, height: 254 }}
      >
        <BarChart
          data={data}
          layout="vertical"
          margin={{ right: 18, left: 0, top: 6, bottom: 6 }}
        >
          <CartesianGrid horizontal={false} stroke="#ded6c9" />
          <XAxis
            type="number"
            domain={[
              0,
              report.details.filter((p) => p.mode === "Protected").length,
            ]}
            tickCount={7}
            tickLine={false}
          />
          <YAxis type="category" dataKey="name" tickLine={false} width={75} />
          <Tooltip cursor={{ fill: "#b48a3a0d" }} isAnimationActive={false} />
          <Bar
            dataKey="Correct"
            fill="var(--chart-correct, #122d73)"
            barSize={10}
            isAnimationActive={false}
          />
          <Bar
            dataKey="Abstentions"
            fill="#e95527"
            barSize={10}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </figure>
  );
}
