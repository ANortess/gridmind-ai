
import { useId } from 'react';

import {
  Area,
  AreaChart,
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
} from 'recharts';

import { numberES } from '../utils';

export default function Chart({
  data = [],
  type = 'area',
  unit = '€/MWh',
  height = 300,
  color = '#58c7ff',
}) {
  const id = useId().replaceAll(':', '');

  if (!data.length) {
    return (
      <div className="gm-empty">
        No hay datos disponibles para este gráfico.
      </div>
    );
  }

  const esComparacion = type === 'comparison';

  const axis = (
    <>
      <CartesianGrid
        stroke="#25384f"
        strokeDasharray="3 4"
      />

      <XAxis
        dataKey="label"
        minTickGap={28}
        tick={{
          fontSize: 11,
          fill: '#8fa8c1',
        }}
        tickLine={false}
        axisLine={false}
      />

      <YAxis
        width={67}
        domain={['auto', 'auto']}
        tick={{
          fontSize: 11,
          fill: '#8fa8c1',
        }}
        tickLine={false}
        axisLine={false}
      />

      <Tooltip
        contentStyle={{
          background: '#142139',
          border: '1px solid #354762',
          borderRadius: 12,
          color: '#edf4ff',
        }}
        formatter={(value, name) => [
          `${numberES(value)} ${unit}`,
          esComparacion ? name : 'Valor',
        ]}
        labelFormatter={(_, items) =>
          items?.[0]?.payload?.fecha || ''
        }
      />
    </>
  );

  return (
    <div
      className="gm-chart"
      style={{ height }}
    >
      <ResponsiveContainer
        width="100%"
        height="100%"
      >
        {type === 'bar' ? (
          <BarChart data={data}>
            {axis}

            <Bar
              dataKey="valor"
              fill={color}
              radius={[5, 5, 0, 0]}
            />
          </BarChart>
        ) : esComparacion ? (
          <LineChart data={data}>
            {axis}

            <Legend
              verticalAlign="top"
              height={36}
              wrapperStyle={{
                color: '#edf4ff',
                fontSize: 12,
              }}
            />

            <Line
              type="monotone"
              dataKey="real"
              name="Precio real"
              stroke="#58c7ff"
              strokeWidth={2.5}
              dot={false}
              activeDot={{ r: 5 }}
              connectNulls={false}
            />

            <Line
              type="monotone"
              dataKey="estimado"
              name="Predicción Ridge"
              stroke="#a993ff"
              strokeWidth={2.5}
              dot={false}
              activeDot={{ r: 5 }}
              connectNulls={false}
            />
          </LineChart>
        ) : type === 'line' ? (
          <LineChart data={data}>
            {axis}

            <Line
              type="monotone"
              dataKey="valor"
              stroke={color}
              strokeWidth={2.5}
              dot={false}
            />
          </LineChart>
        ) : (
          <AreaChart data={data}>
            <defs>
              <linearGradient
                id={id}
                x1="0"
                y1="0"
                x2="0"
                y2="1"
              >
                <stop
                  offset="0%"
                  stopColor={color}
                  stopOpacity={0.28}
                />
                <stop
                  offset="100%"
                  stopColor={color}
                  stopOpacity={0.01}
                />
              </linearGradient>
            </defs>

            {axis}

            <Area
              dataKey="valor"
              type="monotone"
              stroke={color}
              strokeWidth={2.5}
              fill={`url(#${id})`}
              dot={false}
            />
          </AreaChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}
