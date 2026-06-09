import { useState, useEffect, useRef, useCallback, useMemo } from 'react'
import { HotTable } from '@handsontable/react'
import { registerAllModules } from 'handsontable/registry'
import 'handsontable/styles/handsontable.min.css'
import 'handsontable/styles/ht-theme-main.min.css'
import { Button, Space, message, Popconfirm, Tag, Input } from 'antd'
import { ReloadOutlined, PlusOutlined, DeleteOutlined, SearchOutlined } from '@ant-design/icons'
import api from '../api/axios'

registerAllModules()

// ─── Лейблы для автодополнения ─────────────────────────────────────────────
const clientLabel  = (c) => c.short_name || c.name
const termLabel    = (t) => t.name
const carrierLabel = (c) => c.name
const driverLabel  = (d) => d.full_name
const vehicleLabel = (v) => v.plate_number   // только гос. номер

// ─── Маппинг display-поле → id-поле в API ──────────────────────────────────
const DISPLAY_TO_ID = {
  client_display:           'client_id',
  arrival_terminal_display: 'arrival_terminal_id',
  dropoff_terminal_display: 'dropoff_terminal_id',
  carrier_display:          'carrier_id',
  driver_display:           'driver_id',
  vehicle_display:          'vehicle_id',
}

// ─── Вычисляемые поля (не сохраняются в БД) ────────────────────────────────
const VIRTUAL_FIELDS = new Set([
  'month_display', 'sender2_display', 'route_text_display', 'transport_type_display',
])

// Денежные поля — требуют нормализации запятой в точку перед отправкой в API
const DECIMAL_FIELDS = new Set([
  'carrier_price_with_vat', 'transcont_cost', 'eurosib_fesco_cost',
  'security_cost', 'vat_amount', 'total_cost', 'client_rate', 'income',
])

// "15110,92" или "15110.92" → 15110.92 (число), null если нераспознано
function normalizeDecimal(val) {
  if (val === null || val === undefined || val === '') return null
  if (typeof val === 'number') return Number.isFinite(val) ? val : null
  const n = parseFloat(String(val).trim().replace(',', '.'))
  return Number.isFinite(n) ? n : null
}

// ─── Поля данных, отправляемых в API ───────────────────────────────────────
const API_DATA_FIELDS = [
  'origin_city', 'destination_city', 'container_type', 'container_number',
  'waybill_number', 'seals', 'box_count', 'departure_date',
  'unloading_warehouse', 'sender', 'receiver', 'loading_date',
  'planned_arrival_date', 'actual_arrival_date', 'unloading_date',
  'free_storage_until', 'storage_days', 'trailer_number', 'vehicle_brand',
  'decrediting_order', 'instructions_from',
  'notes', 'carrier_price_with_vat', 'transcont_cost',
  'eurosib_fesco_cost', 'security_cost', 'vat_amount', 'total_cost',
  'client_rate', 'income', 'invoice_number_dt', 'invoice_dt_date',
  'carrier_invoice_number', 'carrier_invoice_date', 'payment_date',
]

// Поля-даты — нужна нормализация перед отправкой в API (ISO YYYY-MM-DD)
const DATE_FIELDS = new Set([
  'departure_date', 'planned_arrival_date',
  'unloading_date', 'free_storage_until', 'loading_date',
  'invoice_dt_date', 'carrier_invoice_date', 'payment_date',
])

// Поля-время — нормализация в формат HH:MM перед отправкой в API
const TIME_FIELDS = new Set(['actual_arrival_date'])

// Разобрать дату из любого формата → объект Date (или null)
function parseDate(str) {
  if (!str || typeof str !== 'string') return null
  // ISO: YYYY-MM-DD
  if (/^\d{4}-\d{2}-\d{2}$/.test(str)) return new Date(str + 'T00:00:00')
  // ДД.ММ.ГГГГ
  const r4 = str.match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})$/)
  if (r4) return new Date(`${r4[3]}-${r4[2].padStart(2,'0')}-${r4[1].padStart(2,'0')}T00:00:00`)
  // ДД.ММ.ГГ (2 цифры года)
  const r2 = str.match(/^(\d{1,2})\.(\d{1,2})\.(\d{2})$/)
  if (r2) {
    const yr = parseInt(r2[3]) < 50 ? `20${r2[3].padStart(2,'0')}` : `19${r2[3].padStart(2,'0')}`
    return new Date(`${yr}-${r2[2].padStart(2,'0')}-${r2[1].padStart(2,'0')}T00:00:00`)
  }
  return null
}

// ISO YYYY-MM-DD → ДД.ММ.ГГ (для отображения в ячейках)
function formatDateDisplay(isoStr) {
  if (!isoStr || typeof isoStr !== 'string') return isoStr
  const m = isoStr.match(/^(\d{4})-(\d{2})-(\d{2})/)
  if (!m) return isoStr
  return `${m[3]}.${m[2]}.${m[1].slice(2)}`
}

// Любой формат → ISO YYYY-MM-DD (для отправки в API)
function normalizeDate(val) {
  if (!val || typeof val !== 'string') return null
  // Уже ISO
  if (/^\d{4}-\d{2}-\d{2}$/.test(val)) return val
  // Разбираем через parseDate и конвертируем в ISO
  const d = parseDate(val)
  if (!d || isNaN(d.getTime())) return null
  const yr  = d.getFullYear()
  const mo  = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${yr}-${mo}-${day}`
}

// Любой формат → HH:MM (для поля времени прибытия на склад)
// Принимает: "10-00", "10.00", "1000", "10:00", "10" → "10:00"
function normalizeTime(val) {
  if (!val || typeof val !== 'string') return null
  const s = val.trim()
  if (!s) return null
  // Уже HH:MM
  const already = s.match(/^(\d{1,2}):(\d{2})$/)
  if (already) return `${already[1].padStart(2, '0')}:${already[2]}`
  // HH-MM или HH.MM
  const sep = s.match(/^(\d{1,2})[-.](\d{2})$/)
  if (sep) return `${sep[1].padStart(2, '0')}:${sep[2]}`
  // HHMM (4 цифры подряд)
  if (/^\d{4}$/.test(s)) return `${s.slice(0, 2)}:${s.slice(2)}`
  // Только часы (1–2 цифры)
  if (/^\d{1,2}$/.test(s)) return `${s.padStart(2, '0')}:00`
  return s  // не распознано — оставляем как есть
}

const MONTHS_RU = [
  'Январь','Февраль','Март','Апрель','Май','Июнь',
  'Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь',
]

// BIC-коды контейнеров в собственности Трансконтейнера / РЖД
const TRANSCONT_PREFIXES = new Set(['TKRU', 'RZDU', 'DLRU', 'GQRU'])

function getMonthDisplay(dateStr) {
  const d = parseDate(dateStr)
  return d ? MONTHS_RU[d.getMonth()] : ''
}

// Вычислить дату окончания бесплатного хранения
// Клещиха + Трансконтейнер = 10 дней, всё остальное = 3 дня
// Возвращает дату в формате ДД.ММ.ГГ (как вводит пользователь)
function getFreeStorageUntil(row, refs) {
  const dep = parseDate(row.planned_arrival_date)  // считаем от план. прибытия
  if (!dep) return undefined

  const prefix = (row.container_number || '').toUpperCase().slice(0, 4)
  const isTranscont = TRANSCONT_PREFIXES.has(prefix)

  const terminal = refs.terminals.find(t => t.id === row.dropoff_terminal_id)
  const isKleschikha = terminal ? terminal.name.toLowerCase().includes('клещих') : false

  const freeDays = (isTranscont && isKleschikha) ? 10 : 3
  const result = new Date(dep)
  result.setDate(result.getDate() + freeDays)
  // Формат ДД.ММ.ГГ — совпадает со стилем ввода пользователя
  const dd = String(result.getDate()).padStart(2, '0')
  const mm = String(result.getMonth() + 1).padStart(2, '0')
  const yy = String(result.getFullYear()).slice(2)
  return `${dd}.${mm}.${yy}`
}

// Вычислить дни хранения: план. доставка − бесплатно до
// Отрицательное/0 = хранение бесплатно, положительное = платные дни
function getStorageDays(row) {
  const free     = parseDate(row.free_storage_until)
  const delivery = parseDate(row.unloading_date)   // план доставки на склад
  if (!free || !delivery) return null
  return Math.ceil((delivery - free) / (1000 * 60 * 60 * 24))
}

// Поля, при изменении которых пересчитывается бесплатное хранение
const STORAGE_TRIGGERS   = new Set(['planned_arrival_date', 'container_number', 'dropoff_terminal_display', 'dropoff_terminal_id'])
// Поля, при изменении которых пересчитываются дни хранения
const PAID_DAYS_TRIGGERS = new Set(['unloading_date', 'free_storage_until'])
// Поля, при изменении которых пересчитываются стоимости хранения и итого
const TRANSCONT_COST_TRIGGERS = new Set(['storage_days', 'dropoff_terminal_display', 'dropoff_terminal_id'])
const EUROSIB_COST_TRIGGERS   = new Set(['storage_days', 'unloading_warehouse'])
const TOTAL_COST_TRIGGERS     = new Set(['carrier_price_with_vat', 'transcont_cost', 'eurosib_fesco_cost', 'security_cost', 'vat_amount'])
const INCOME_TRIGGERS         = new Set(['client_rate'])

// Стоимость хранения у Трансконтейнера (Клещиха × дни × 2500)
function getTranscontCost(row, refs) {
  // Сначала проверяем терминал — если не Клещиха, не трогаем поле
  const terminal = refs.terminals.find(t => t.id === row.dropoff_terminal_id)
  const name = terminal ? terminal.name : (row.dropoff_terminal_display || '')
  if (!name.toLowerCase().includes('клещих')) return null

  // Дни хранения: берём из поля, если нет — вычисляем из дат
  let days = (row.storage_days !== null && row.storage_days !== undefined)
    ? Number(row.storage_days)
    : (getStorageDays(row) ?? 0)
  if (!Number.isFinite(days)) days = 0
  return days > 0 ? days * 2500 : 0
}

// Стоимость хранения у Евросиба (станция прибытия содержит «евросиб» × дни × 2000)
function getEurosibCost(row) {
  // Сначала проверяем станцию — если не Евросиб, не трогаем поле
  const station = (row.unloading_warehouse || '').toLowerCase()
  if (!station.includes('евросиб')) return null

  let days = (row.storage_days !== null && row.storage_days !== undefined)
    ? Number(row.storage_days)
    : (getStorageDays(row) ?? 0)
  if (!Number.isFinite(days)) days = 0
  return days > 0 ? days * 2000 : 0
}

// Итого = перевозчик + трансконт + евросиб/феско + охрана б/НДС + НДС охраны
function calcTotalCost(row) {
  const n = (v) => (Number.isFinite(Number(v)) ? Number(v) : 0)
  return n(row.carrier_price_with_vat) + n(row.transcont_cost) + n(row.eurosib_fesco_cost) + n(row.security_cost) + n(row.vat_amount)
}

// Доход = Ставка клиенту − Итого затраты (null если ставка не задана)
function calcIncome(row) {
  const rate = Number(row.client_rate)
  if (!Number.isFinite(rate)) return null
  const total = Number(row.total_cost)
  return rate - (Number.isFinite(total) ? total : 0)
}

// Рендерер денежных ячеек: «0,00», выравнивание вправо, без символа валюты
// Корректно обрабатывает как числа, так и строки с запятой («15110,92»)
function moneyRenderer(instance, td, row, col, prop, value) {
  td.style.textAlign = 'right'
  td.style.paddingRight = '4px'
  if (value === null || value === undefined || value === '') {
    td.innerText = ''
    return
  }
  const num = normalizeDecimal(value)
  td.innerText = num !== null ? num.toFixed(2).replace('.', ',') : String(value)
}

// ДжТИ → Азимут, ДжТИ-р → Ребилд
function getSender2(sender) {
  if (!sender) return ''
  const s = sender.toLowerCase()
  if (s.includes('джти-р') || s.includes('джти р')) return 'Ребилд'
  if (s.includes('джти')) return 'Азимут'
  return ''
}

// Маршрут: Склад выгрузки — Машкомплект (если ДжТИ) — Терминал сдачи
function getRouteText(row, refs) {
  const parts = []
  if (row.unloading_warehouse) parts.push(row.unloading_warehouse)
  const sl = (row.sender || '').toLowerCase()
  if (sl.includes('джти')) parts.push('Машкомплект')
  if (row.dropoff_terminal_id) {
    const term = refs.terminals.find(t => t.id === row.dropoff_terminal_id)
    if (term) parts.push(term.name)
  }
  return parts.join(' — ')
}

// Тип машины: "Контейнер XXXX" или пусто
function getTransportType(row) {
  if (row.container_number) return `Контейнер ${row.container_number}`
  return ''
}

const EMPTY_REFS = {
  clients: [], terminals: [], carriers: [], drivers: [], vehicles: [],
}

export default function WorkTable() {
  const [data, setData]               = useState([])
  const [saving, setSaving]           = useState(false)
  const [selectedRow, setSelectedRow] = useState(null)
  const [refs, setRefs]               = useState(EMPTY_REFS)
  const [searchQuery, setSearchQuery] = useState('')

  const hotRef    = useRef(null)
  const dataRef   = useRef([])
  const refsRef   = useRef(EMPTY_REFS)
  const saveTimer = useRef(null)

  // ─── Найти объект по ID и вернуть его лейбл ──────────────────────────────
  const findById = useCallback((arr, id, labelFn) => {
    if (!id) return ''
    const found = arr.find(x => x.id === id)
    return found ? labelFn(found) : ''
  }, [])

  // ─── Найти ID по display-строке ──────────────────────────────────────────
  const resolveId = useCallback((displayField, displayValue) => {
    if (!displayValue) return null
    const r = refsRef.current
    const cfg = {
      client_display:           [r.clients,   clientLabel],
      arrival_terminal_display: [r.terminals, termLabel],
      dropoff_terminal_display: [r.terminals, termLabel],
      carrier_display:          [r.carriers,  carrierLabel],
      driver_display:           [r.drivers,   driverLabel],
      vehicle_display:          [r.vehicles,  vehicleLabel],
    }
    const entry = cfg[displayField]
    if (!entry) return null
    const [arr, labelFn] = entry
    const found = arr.find(x => labelFn(x) === displayValue)
    return found?.id ?? null
  }, [])

  // ─── Пересчитать вычисляемые поля строки ─────────────────────────────────
  const recomputeVirtual = useCallback((row) => {
    const r = refsRef.current
    return {
      month_display:          getMonthDisplay(row.unloading_date),
      sender2_display:        getSender2(row.sender),
      route_text_display:     getRouteText(row, r),
      transport_type_display: getTransportType(row),
    }
  }, [])

  // ─── Преобразовать ответ API в строку таблицы ─────────────────────────────
  const shipmentToRow = useCallback((s) => {
    const r = refsRef.current
    // Конвертируем ISO даты (2026-02-14) в формат ДД.ММ.ГГ (14.02.26)
    const dateConverted = { ...s }
    for (const f of DATE_FIELDS) {
      if (dateConverted[f]) dateConverted[f] = formatDateDisplay(dateConverted[f])
    }
    const base = {
      ...dateConverted,
      client_display:           findById(r.clients,   s.client_id,           clientLabel),
      arrival_terminal_display: findById(r.terminals, s.arrival_terminal_id, termLabel),
      dropoff_terminal_display: findById(r.terminals, s.dropoff_terminal_id, termLabel),
      carrier_display:          findById(r.carriers,  s.carrier_id,          carrierLabel),
      driver_display:           findById(r.drivers,   s.driver_id,           driverLabel),
      vehicle_display:          findById(r.vehicles,  s.vehicle_id,          vehicleLabel),
    }
    const withVirtual = { ...base, ...recomputeVirtual(base) }
    // Итого всегда показывает актуальную сумму (даже если в БД было null)
    withVirtual.total_cost = calcTotalCost(withVirtual)
    return withVirtual
  }, [findById, recomputeVirtual])

  const loadRefs = useCallback(async () => {
    try {
      const [cl, te, ca, dr, ve] = await Promise.all([
        api.get('/api/clients'),
        api.get('/api/terminals'),
        api.get('/api/carriers'),
        api.get('/api/drivers'),
        api.get('/api/vehicles'),
      ])
      const newRefs = {
        clients:   cl.data,
        terminals: te.data,
        carriers:  ca.data,
        drivers:   dr.data,
        vehicles:  ve.data,
      }
      refsRef.current = newRefs
      setRefs(newRefs)
    } catch {
      message.error('Ошибка загрузки справочников')
    }
  }, [])

  const fetchData = useCallback(async () => {
    try {
      const res = await api.get('/api/shipments')
      const rows = res.data.map(shipmentToRow)
      dataRef.current = rows
      setData([...rows])
    } catch {
      message.error('Ошибка загрузки перевозок')
    }
  }, [shipmentToRow])

  const handleRefresh = useCallback(async () => {
    await loadRefs()
    await fetchData()
  }, [loadRefs, fetchData])

  useEffect(() => {
    handleRefresh()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // ─── Автосоздание водителя если не найден в справочнике ──────────────────
  const ensureDriver = useCallback(async (name) => {
    if (!name) return null
    const existing = refsRef.current.drivers.find(d => driverLabel(d) === name)
    if (existing) return existing.id
    try {
      const res = await api.post('/api/drivers', { full_name: name })
      const newDriver = res.data
      const updated = { ...refsRef.current, drivers: [...refsRef.current.drivers, newDriver] }
      refsRef.current = updated
      setRefs(updated)
      message.success(`Водитель «${name}» добавлен в справочник`)
      return newDriver.id
    } catch {
      message.error(`Не удалось добавить водителя «${name}»`)
      return null
    }
  }, [])

  // ─── Из строки таблицы собрать payload для API ───────────────────────────
  const buildPayload = useCallback((row) => {
    const payload = {}
    for (const [dispField, idField] of Object.entries(DISPLAY_TO_ID)) {
      const id = row[idField] ?? resolveId(dispField, row[dispField])
      if (id) payload[idField] = id
    }
    for (const field of API_DATA_FIELDS) {
      let val = row[field]
      if (DATE_FIELDS.has(field)) {
        val = normalizeDate(typeof val === 'string' ? val : null)
      } else if (TIME_FIELDS.has(field)) {
        val = normalizeTime(typeof val === 'string' ? val : null)
      } else if (DECIMAL_FIELDS.has(field)) {
        val = normalizeDecimal(val)
      } else {
        val = (val === '' || val === undefined) ? null : val
      }
      payload[field] = val
    }
    return payload
  }, [resolveId])

  // ─── Сохранить строку (POST или PUT) ─────────────────────────────────────
  const saveRow = useCallback(async (rowIndex) => {
    const row = dataRef.current[rowIndex]
    if (!row) return

    // Не сохраняем полностью пустые строки
    const realValues = [
      ...API_DATA_FIELDS.map(f => row[f]),
      ...Object.keys(DISPLAY_TO_ID).map(d => row[d]),
    ]
    if (!realValues.some(v => v !== null && v !== undefined && v !== '')) return

    const payload = buildPayload(row)

    if (row.driver_display && !payload.driver_id) {
      payload.driver_id = await ensureDriver(row.driver_display)
    }

    setSaving(true)
    try {
      if (row.id) {
        await api.put(`/api/shipments/${row.id}`, payload)
      } else {
        const res = await api.post('/api/shipments', payload)
        const newRow = shipmentToRow(res.data)
        const updated = [...dataRef.current]
        updated[rowIndex] = newRow
        dataRef.current = updated
        setData([...updated])
      }
    } catch (e) {
      const detail = e.response?.data?.detail
      if (Array.isArray(detail)) {
        // Pydantic validation error — показываем конкретное поле
        const msg = detail.map(d => `${d.loc?.slice(-1)[0] ?? '?'}: ${d.msg}`).join('; ')
        message.error(`Ошибка валидации: ${msg}`, 6)
      } else {
        message.error(detail || 'Ошибка сохранения строки')
      }
    } finally {
      setSaving(false)
    }
  }, [buildPayload, ensureDriver, shipmentToRow])

  // ─── Обработка изменений ячеек Handsontable ───────────────────────────────
  const handleAfterChange = useCallback((changes, source) => {
    if (!changes || source === 'loadData' || source === 'autocompute') return

    changes.forEach(([row, prop, , newVal]) => {
      const current = dataRef.current[row] || {}

      // Нормализация денежных полей: "15110,92" → 15110.92 сразу при вводе
      const cellVal = DECIMAL_FIELDS.has(prop) ? (normalizeDecimal(newVal) ?? newVal) : newVal
      const updated = { ...current, [prop]: cellVal }

      // Обновляем ID при изменении display-поля
      if (prop in DISPLAY_TO_ID) {
        updated[DISPLAY_TO_ID[prop]] = resolveId(prop, newVal)
      }

      // Пересчитываем виртуальные поля (не сохраняются в БД)
      const virtual = recomputeVirtual(updated)
      Object.assign(updated, virtual)

      // ── Авто-расчёт бесплатного хранения ──
      // Если денежное поле нормализовано (строка→число) — обновляем ячейку
      const autoUpdates = {}
      if (cellVal !== newVal && DECIMAL_FIELDS.has(prop)) autoUpdates[prop] = cellVal
      if (STORAGE_TRIGGERS.has(prop)) {
        const fsu = getFreeStorageUntil(updated, refsRef.current)
        if (fsu !== undefined) {
          autoUpdates.free_storage_until = fsu
          updated.free_storage_until = fsu
        }
      }
      // ── Авто-расчёт дней платного хранения ──
      if (PAID_DAYS_TRIGGERS.has(prop) || 'free_storage_until' in autoUpdates) {
        const sd = getStorageDays(updated)
        if (sd !== null) {
          autoUpdates.storage_days = sd
          updated.storage_days = sd
        }
      }
      // ── Дата погрузки = план. доставка (если изменилась план. доставка) ──
      if (prop === 'unloading_date' && newVal) {
        autoUpdates.loading_date = newVal
        updated.loading_date = newVal
      }
      // ── Трансконтейнер = Клещиха × дни × 2500 ──
      // 'storage_days' in autoUpdates — когда дни пересчитались автоматически выше
      if (TRANSCONT_COST_TRIGGERS.has(prop) || 'storage_days' in autoUpdates) {
        const tc = getTranscontCost(updated, refsRef.current)
        if (tc !== null) {
          autoUpdates.transcont_cost = tc
          updated.transcont_cost = tc
        }
      }
      // ── Евросиб/Феско = станция Евросиб × дни × 2000 ──
      if (EUROSIB_COST_TRIGGERS.has(prop) || 'storage_days' in autoUpdates) {
        const ec = getEurosibCost(updated)
        if (ec !== null) {
          autoUpdates.eurosib_fesco_cost = ec
          updated.eurosib_fesco_cost = ec
        }
      }
      // ── Итого = перевозчик + трансконт + евросиб + НДС охраны ──
      if (TOTAL_COST_TRIGGERS.has(prop) || 'transcont_cost' in autoUpdates || 'eurosib_fesco_cost' in autoUpdates) {
        autoUpdates.total_cost = calcTotalCost(updated)
        updated.total_cost = autoUpdates.total_cost
      }
      // ── Доход = Ставка клиенту − Итого ──
      if (INCOME_TRIGGERS.has(prop) || 'total_cost' in autoUpdates) {
        const inc = calcIncome(updated)
        if (inc !== null) {
          autoUpdates.income = inc
          updated.income = inc
        }
      }
      // ── Получатель из Отправителя (ДжТИ → ДжиТиАй) ──
      if (prop === 'sender') {
        const sl = (newVal || '').toLowerCase()
        if (sl.includes('джти')) {
          autoUpdates.receiver = 'ДжиТиАй'
          updated.receiver = 'ДжиТиАй'
        }
      }
      // ── Прицеп и марка авто из справочника ТС ──
      if (prop === 'vehicle_display') {
        const vid = resolveId('vehicle_display', newVal)
        const vehicle = refsRef.current.vehicles.find(v => v.id === vid)
        if (vehicle) {
          autoUpdates.trailer_number = vehicle.trailer_number || ''
          updated.trailer_number     = vehicle.trailer_number || ''
          autoUpdates.vehicle_brand  = vehicle.type || ''
          updated.vehicle_brand      = vehicle.type || ''
        }
      }

      dataRef.current[row] = updated

      // Обновляем ячейки в Handsontable без рекурсии (source='autocompute')
      const hot = hotRef.current?.hotInstance
      if (hot) {
        Object.entries(virtual).forEach(([k, v]) => {
          hot.setDataAtRowProp(row, k, v, 'autocompute')
        })
        Object.entries(autoUpdates).forEach(([k, v]) => {
          hot.setDataAtRowProp(row, k, v, 'autocompute')
        })
      }

      if (saveTimer.current) clearTimeout(saveTimer.current)
      saveTimer.current = setTimeout(() => saveRow(row), 800)
    })
  }, [resolveId, recomputeVirtual, saveRow])

  // ─── Добавить строку с дефолтными значениями ─────────────────────────────
  const handleAddRow = useCallback(() => {
    const newRow = {
      origin_city:      'СПб',
      destination_city: 'Новосибирск',
      container_type:   '40НС',
      security_cost:    4200,
      vat_amount:       630,
      total_cost:       4830,  // 0+0+0+4200+630
    }
    const updated = [...dataRef.current, newRow]
    dataRef.current = updated
    setData([...updated])
  }, [])

  // ─── Удалить выбранную строку ─────────────────────────────────────────────
  const handleDelete = useCallback(async () => {
    if (selectedRow === null) return
    const row = dataRef.current[selectedRow]
    if (row?.id) {
      try {
        await api.delete(`/api/shipments/${row.id}`)
        message.success('Перевозка удалена')
      } catch {
        message.error('Ошибка удаления')
        return
      }
    }
    const updated = dataRef.current.filter((_, i) => i !== selectedRow)
    dataRef.current = updated
    setData([...updated])
    setSelectedRow(null)
  }, [selectedRow])

  // ─── Поиск по таблице ────────────────────────────────────────────────────
  const handleSearch = useCallback((e) => {
    const query = e.target.value
    setSearchQuery(query)
    const hot = hotRef.current?.hotInstance
    if (!hot) return
    hot.getPlugin('search').query(query)
    hot.render()
  }, [])

  // ─── Конфигурация столбцов (пересчитывается при загрузке справочников) ────
  const columns = useMemo(() => {
    const r = refsRef.current
    const dropoffLabels  = r.terminals.filter(t => t.type === 'dropoff').map(termLabel)
    const arrivalLabels  = r.terminals.filter(t => t.type === 'arrival').map(termLabel)
    const allTermLabels  = r.terminals.map(termLabel)

    return [
      // 0. Номер строки (сортировка по порядку добавления)
      { data: 'id',                   title: '№',                  width: 55,  readOnly: true, type: 'numeric' },
      // 1. Месяц (readonly, из даты план. доставки)
      { data: 'month_display',        title: 'Месяц',              width: 90,  readOnly: true },
      // 2. Откуда
      { data: 'origin_city',          title: 'Откуда',             width: 140 },
      // 3. Куда
      { data: 'destination_city',     title: 'Куда',               width: 140 },
      // 4. Тип
      { data: 'container_type',       title: 'Тип',                width: 80 },
      // 5. Номер контейнера
      { data: 'container_number',     title: 'Контейнер',          width: 130 },
      // 6. ЖД накладная
      { data: 'waybill_number',       title: 'ЖДН',                width: 130 },
      // 7. Пломбы
      { data: 'seals',                title: 'Пломбы',             width: 120 },
      // 8. Дата отправки
      { data: 'departure_date',       title: 'Дата отправки',      width: 120 },
      // 9. Станция прибытия — автодополнение из терминалов, допускает свободный текст
      {
        data: 'unloading_warehouse',  title: 'Станция прибытия',   width: 160,
        type: 'autocomplete', strict: false, allowInvalid: true, trimDropdown: false,
        source: allTermLabels,
      },
      // 10. Отправитель (ДжТИ / ДжТИ-р)
      { data: 'sender',               title: 'Отправитель',        width: 150 },
      // 11. Кол-во коробов
      { data: 'box_count',            title: 'Коробов',            width: 85 },
      // 12. План прибытия на ст. назначения
      { data: 'planned_arrival_date', title: 'План. прибытие',     width: 130 },
      // 13. Бесплатное хранение до
      { data: 'free_storage_until',   title: 'Бесплатно до',       width: 125 },
      // 14. План доставки на склад
      { data: 'unloading_date',       title: 'План. доставка',     width: 125 },
      // 15. Время прибытия на склад (фактическое)
      { data: 'actual_arrival_date',  title: 'Время прибытия на склад', width: 145 },
      // 16. Дни платного хранения
      { data: 'storage_days',         title: 'Дни хранения',       width: 120, type: 'numeric' },
      // 17. Перевозчик
      {
        data: 'carrier_display',      title: 'Перевозчик',         width: 160,
        type: 'autocomplete', strict: false, allowInvalid: true, trimDropdown: false,
        source: r.carriers.map(carrierLabel),
      },
      // 18. Заказ (поручение)
      { data: 'decrediting_order',    title: 'Заказ',              width: 130 },
      // 19. Терминал сдачи
      {
        data: 'dropoff_terminal_display', title: 'Терминал сдачи', width: 175,
        type: 'autocomplete', strict: false, allowInvalid: true, trimDropdown: false,
        source: dropoffLabels,
      },
      // 20. Запрос инструкций
      { data: 'instructions_from',    title: 'Запрос инструкций',  width: 160 },
      // 21. Клиент
      {
        data: 'client_display',       title: 'Клиент',             width: 180,
        type: 'autocomplete', strict: false, allowInvalid: true, trimDropdown: false,
        source: r.clients.map(clientLabel),
      },
      // 22. Дата погрузки
      { data: 'loading_date',         title: 'Дата погрузки',      width: 125 },
      // 23. Дата разгрузки (авто из план. доставки, редактируемо)
      { data: 'unloading_date',       title: 'Дата разгрузки',     width: 125 },
      // 24. Заказчик (ДжТИ→Азимут, ДжТИ-р→Ребилд)
      { data: 'sender2_display',      title: 'Заказчик',           width: 145, readOnly: true },
      // 25. Получатель
      { data: 'receiver',             title: 'Получатель',         width: 150 },
      // 26. Маршрут (авто: склад — Машкомплект — терминал)
      { data: 'route_text_display',   title: 'Маршрут',            width: 230, readOnly: true },
      // 27. Номер авто (autocomplete, выбор из справочника ТС)
      {
        data: 'vehicle_display',      title: 'Номер а/м',          width: 130,
        type: 'autocomplete', strict: false, allowInvalid: true, trimDropdown: false,
        source: r.vehicles.map(vehicleLabel),
      },
      // 28. Номер прицепа (авто из справочника ТС, редактируемо)
      { data: 'trailer_number',        title: 'Прицеп',            width: 120 },
      // 29. Марка авто (авто из справочника ТС, редактируемо)
      { data: 'vehicle_brand',         title: 'Марка а/м',         width: 130 },
      // 30. Перевозчик (дубль col 17)
      { data: 'carrier_display',       title: 'Перевозчик',        width: 160, readOnly: true },
      // 31. Тип машины (readonly, авто)
      { data: 'transport_type_display', title: 'Тип машины',       width: 160, readOnly: true },
      // 32. Водитель
      {
        data: 'driver_display',       title: 'Водитель',           width: 160,
        type: 'autocomplete', strict: false, allowInvalid: true, trimDropdown: false,
        source: r.drivers.map(driverLabel),
      },
      // 33. Платное хранение (дубль col 16)
      { data: 'storage_days',         title: 'Платное хранение',   width: 130, type: 'numeric', readOnly: true },
      // 34. Затраты перевозчик
      { data: 'carrier_price_with_vat', title: 'Затр. перевозчик', width: 140, type: 'numeric', renderer: moneyRenderer },
      // 35. Трансконтейнер (авто: Клещиха × дни × 2500)
      { data: 'transcont_cost',       title: 'Трансконтейнер',     width: 130, type: 'numeric', renderer: moneyRenderer },
      // 36. Евросиб/Феско (авто: ст. Евросиб × дни × 2000)
      { data: 'eurosib_fesco_cost',   title: 'Евросиб/Феско',      width: 120, type: 'numeric', renderer: moneyRenderer },
      // 37. Охрана без НДС (дефолт 4200,00)
      { data: 'security_cost',        title: 'Охрана б/НДС',       width: 120, type: 'numeric', renderer: moneyRenderer },
      // 38. НДС охрана (дефолт 630,00)
      { data: 'vat_amount',           title: 'НДС охрана',         width: 100, type: 'numeric', renderer: moneyRenderer },
      // 39. Итого затраты (авто = 34+35+36+38)
      { data: 'total_cost',           title: 'Итого',              width: 110, type: 'numeric', renderer: moneyRenderer },
      // 40. Ставка клиенту
      { data: 'client_rate',          title: 'Ставка клиенту',     width: 130, type: 'numeric', renderer: moneyRenderer },
      // 41. Доход
      { data: 'income',               title: 'Доход',              width: 100, type: 'numeric', renderer: moneyRenderer },
      // 42. Номер счёта
      { data: 'invoice_number_dt',    title: '№ счёта',            width: 130 },
      // 43. Дата счёта
      { data: 'invoice_dt_date',      title: 'Дата счёта',         width: 115 },
      // 44. Номер С/Ф перевозчика
      { data: 'carrier_invoice_number', title: '№ С/Ф перевозчика', width: 155 },
      // 45. Дата С/Ф перевозчика
      { data: 'carrier_invoice_date', title: 'Дата С/Ф',           width: 115 },
      // 46. Дата оплаты
      { data: 'payment_date',         title: 'Дата оплаты',        width: 120 },
    ]
  }, [refs]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="worktable-wrap" style={{ display: 'flex', flexDirection: 'column', gap: 12, height: '100%' }}>
      <style>{`
        .worktable-wrap .handsontable th {
          white-space: normal !important;
          word-break: break-word;
          line-height: 1.35;
          padding: 3px 6px;
          vertical-align: middle;
        }
        .worktable-wrap .handsontable .htSearchResult {
          background-color: #ffe566 !important;
          color: #000 !important;
        }
      `}</style>

      <Space wrap>
        <Button icon={<PlusOutlined />} onClick={handleAddRow}>
          Добавить строку
        </Button>
        <Button icon={<ReloadOutlined />} onClick={handleRefresh}>
          Обновить
        </Button>
        <Popconfirm
          title="Удалить выбранную строку?"
          description="Это действие нельзя отменить"
          onConfirm={handleDelete}
          okText="Удалить"
          okButtonProps={{ danger: true }}
          cancelText="Отмена"
          disabled={selectedRow === null}
        >
          <Button icon={<DeleteOutlined />} danger disabled={selectedRow === null}>
            Удалить строку
          </Button>
        </Popconfirm>
        <Input
          placeholder="Поиск по таблице..."
          value={searchQuery}
          onChange={handleSearch}
          allowClear
          style={{ width: 240 }}
          prefix={<SearchOutlined />}
        />
        {saving && <Tag color="processing">Сохранение...</Tag>}
      </Space>

      <HotTable
        ref={hotRef}
        data={data}
        columns={columns}
        colHeaders={columns.map(c => c.title)}
        columnHeaderHeight={48}
        rowHeaders={false}
        width="100%"
        height="calc(100vh - 180px)"
        licenseKey="non-commercial-and-evaluation"
        stretchH="none"
        manualColumnResize={true}
        manualRowResize={true}
        contextMenu={true}
        filters={false}
        dropdownMenu={false}
        multiColumnSorting={true}
        search={true}
        copyPaste={true}
        undo={true}
        afterChange={handleAfterChange}
        afterSelectionEnd={(row) => setSelectedRow(row)}
      />
    </div>
  )
}
