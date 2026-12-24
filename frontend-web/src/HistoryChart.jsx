import { useState } from 'react'
import {
  Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { bandOf, formatDateTime, formatHour, formatNumber, formatShortDay, toMs } from './format'

const HOUR = 3_600_000
const RANGES = [
  { hours: 24, label: '24 h', step: 6 },
  { hours: 72, label: '3 jours', step: 24 },
  { hours: 168, label: '7 jours', step: 24 },
]
const still = matchMedia('(prefers-reduced-motion: reduce)').matches

function ChartTooltip({ active, payload, label, unit }) {
  if (!active || !payload?.length) return null
  const { mesure, prevision } = payload[0].payload
  return (
    <div className="tooltip">
      <span>{formatDateTime(label)}</span>
      <strong>{formatNumber(mesure ?? prevision, mesure == null ? 2 : 0)} {unit}</strong>
      <span>{mesure == null ? 'Prévision' : 'Mesure'}, air {bandOf(mesure ?? prevision).label.toLowerCase()}</span>
    </div>
  )
}

export default function HistoryChart({ measurements, forecast }) {
  const [range, setRange] = useState(RANGES[2])
  const data = measurements.slice(-(range.hours + 1)).map((m) => ({ t: toMs(m.timestamp), mesure: m.value }))
  const last = data.at(-1)
  last.prevision = last.mesure // relie la mesure au point prévu
  data.push({ t: toMs(forecast.forecast_timestamp), prevision: forecast.predicted_value })

  const step = range.step * HOUR
  const ticks = []
  for (let t = Math.ceil(data[0].t / step) * step; t <= data.at(-1).t; t += step) ticks.push(t)

  return (
    <section id="historique" className="section reveal">
      <div className="section-head">
        <h2>Les derniers jours, et demain</h2>
        <div className="segmented" role="group" aria-label="Période affichée">
          {RANGES.map((r) => (
            <button key={r.hours} aria-pressed={r === range} onClick={() => setRange(r)}>{r.label}</button>
          ))}
        </div>
      </div>
      <div className="legend">
        <span><i className="key-solid" />Mesures</span>
        <span><i className="key-dashed" />Prévision pour demain</span>
        <span className="legend-unit">Pollution au NO₂, en {forecast.unit}</span>
      </div>
      <div className="chart">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart key={range.hours} data={data} margin={{ top: 24, right: 16, bottom: 0, left: 0 }}>
            <defs>
              <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor="#0b5fff" stopOpacity=".18" />
                <stop offset="1" stopColor="#0b5fff" stopOpacity="0" />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke="#e3e8ee" />
            <XAxis
              dataKey="t" type="number" domain={['dataMin', 'dataMax']} ticks={ticks} minTickGap={12}
              tickFormatter={range.step < 24 ? formatHour : formatShortDay}
              tick={{ fill: '#52606d', fontSize: 13 }} tickLine={false} axisLine={{ stroke: '#c9d2dc' }} tickMargin={10}
            />
            <YAxis width={44} tick={{ fill: '#52606d', fontSize: 13 }} tickLine={false} axisLine={false} />
            <Tooltip content={<ChartTooltip unit={forecast.unit} />} cursor={{ stroke: '#0d1b2a', strokeWidth: 1 }} />
            <ReferenceLine
              x={last.t} stroke="#0d1b2a" strokeDasharray="2 4"
              label={{ value: 'Dernière mesure', position: 'insideTopRight', fill: '#0d1b2a', fontSize: 13, dy: -22 }}
            />
            <Area
              dataKey="mesure" type="monotone" stroke="#0b5fff" strokeWidth={2.5} fill="url(#fill)"
              activeDot={{ r: 5 }} isAnimationActive={!still} animationDuration={1200}
            />
            <Line
              dataKey="prevision" stroke="#d6293a" strokeWidth={2.5} strokeDasharray="6 6"
              dot={({ cx, cy, index }) => index === data.length - 1
                ? <circle key="p" className="forecast-dot" cx={cx} cy={cy} r={6} /> : <g key={index} />}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}
