import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const COLORS = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)"] as const;
const AXIS = { stroke: "var(--line)", tick: { fill: "var(--muted)", fontSize: 13 }, tickLine: false };

export interface ChartProps {
  label: string;
  data: Record<string, string | number>[];
  x: string;
  series: string[];
  kind?: "line" | "bar";
}

export default function ChartIsland({ label, data, x, series, kind = "line" }: ChartProps) {
  const Plot = kind === "bar" ? BarChart : LineChart;
  return (
    <figure className="not-prose my-8">
      <figcaption className="mb-3 font-medium">{label}</figcaption>
      <ResponsiveContainer width="100%" height={280}>
        <Plot data={data} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis dataKey={x} {...AXIS} />
          <YAxis axisLine={false} {...AXIS} />
          <Tooltip
            contentStyle={{ background: "var(--surface)", borderColor: "var(--line)", borderRadius: 8 }}
          />
          {series.length > 1 && <Legend />}
          {series.map((key, index) => {
            const color = COLORS[index % COLORS.length];
            return kind === "bar" ? (
              <Bar key={key} dataKey={key} fill={color} radius={[4, 4, 0, 0]} />
            ) : (
              <Line key={key} dataKey={key} stroke={color} strokeWidth={2} dot={false} />
            );
          })}
        </Plot>
      </ResponsiveContainer>
    </figure>
  );
}
