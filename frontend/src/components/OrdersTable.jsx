import { useState, useEffect, useCallback } from 'react'
import {
  Table, Tag, Button, Space, Input, Select,
  Tooltip, message, Modal, Descriptions, Popconfirm
} from 'antd'
import {
  SearchOutlined, ReloadOutlined,
  EnvironmentOutlined, InfoCircleOutlined, DeleteOutlined
} from '@ant-design/icons'
import api from '../api/axios'

// ─── Функции-лейблы ──────────────────────────────────────────────────────────
const clientLabel  = (c) => c.short_name || c.name
const carrierLabel = (c) => c.name
const driverLabel  = (d) => d.full_name

// Маршрут: Склад выгрузки — Машкомплект (если ДжТИ) — Терминал сдачи
function buildRouteText(shipment, terminals) {
  const parts = []
  if (shipment.unloading_warehouse) parts.push(shipment.unloading_warehouse)
  if ((shipment.sender || '').toLowerCase().includes('джти')) parts.push('Машкомплект')
  if (shipment.dropoff_terminal_id) {
    const term = terminals.find(t => t.id === shipment.dropoff_terminal_id)
    if (term) parts.push(term.name)
  }
  return parts.join(' — ') || '—'
}

export default function ShipmentsTable() {
  const [shipments, setShipments]               = useState([])
  const [loading, setLoading]                   = useState(false)
  const [trackingLoading, setTrackingLoading]   = useState({})
  const [searchText, setSearchText]             = useState('')
  const [clientFilter, setClientFilter]         = useState(null)
  const [detail, setDetail]                     = useState(null)
  const [detailOpen, setDetailOpen]             = useState(false)
  const [refs, setRefs] = useState({
    clients: [], terminals: [], carriers: [], drivers: [],
  })

  const loadRefs = useCallback(async () => {
    try {
      const [cl, te, ca, dr] = await Promise.all([
        api.get('/api/clients'),
        api.get('/api/terminals'),
        api.get('/api/carriers'),
        api.get('/api/drivers'),
      ])
      setRefs({ clients: cl.data, terminals: te.data, carriers: ca.data, drivers: dr.data })
    } catch {
      // не критично
    }
  }, [])

  const fetchShipments = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/api/shipments')
      setShipments(res.data)
    } catch {
      message.error('Ошибка загрузки перевозок')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadRefs()
    fetchShipments()
  }, [loadRefs, fetchShipments])

  // Найти лейбл объекта справочника по его id
  const findName = (arr, id, labelFn) => {
    if (!id) return '—'
    const found = arr.find(x => x.id === id)
    return found ? labelFn(found) : `ID:${id}`
  }

  const handleTrack = async (shipment) => {
    if (!shipment.container_number) {
      message.warning('У этой перевозки нет номера контейнера')
      return
    }
    setTrackingLoading(prev => ({ ...prev, [shipment.id]: true }))
    try {
      const res = await api.post('/api/track', {
        container_number: shipment.container_number,
        shipment_id: shipment.id,
      })
      message.success(`Дислокация: ${res.data.location}`)
      fetchShipments()
    } catch (e) {
      message.error(e.response?.data?.detail || 'Не удалось получить данные трекинга')
    } finally {
      setTrackingLoading(prev => ({ ...prev, [shipment.id]: false }))
    }
  }

  const handleDelete = async (id) => {
    try {
      await api.delete(`/api/shipments/${id}`)
      message.success('Перевозка удалена')
      setShipments(prev => prev.filter(s => s.id !== id))
    } catch {
      message.error('Ошибка удаления')
    }
  }

  const filtered = shipments.filter(s => {
    const clientName = findName(refs.clients, s.client_id, clientLabel)
    const matchSearch = !searchText ||
      s.container_number?.toLowerCase().includes(searchText.toLowerCase()) ||
      s.invoice_number_dt?.toLowerCase().includes(searchText.toLowerCase()) ||
      clientName.toLowerCase().includes(searchText.toLowerCase())
    const matchClient = !clientFilter || s.client_id === clientFilter
    return matchSearch && matchClient
  })

  const columns = [
    {
      title: 'ID',
      dataIndex: 'id',
      width: 60,
      sorter: (a, b) => a.id - b.id,
    },
    {
      title: 'Клиент',
      dataIndex: 'client_id',
      width: 160,
      render: id => findName(refs.clients, id, clientLabel),
      sorter: (a, b) =>
        findName(refs.clients, a.client_id, clientLabel).localeCompare(
          findName(refs.clients, b.client_id, clientLabel)
        ),
    },
    {
      title: 'Контейнер',
      dataIndex: 'container_number',
      width: 130,
      render: v => v ? <code>{v}</code> : '—',
    },
    {
      title: 'Тип',
      dataIndex: 'container_type',
      width: 75,
      render: v => v || '—',
    },
    {
      title: 'Маршрут',
      width: 220,
      render: (_, record) => buildRouteText(record, refs.terminals),
    },
    {
      title: 'Перевозчик',
      dataIndex: 'carrier_id',
      width: 140,
      render: id => findName(refs.carriers, id, carrierLabel),
    },
    {
      title: 'Водитель',
      dataIndex: 'driver_id',
      width: 140,
      render: id => findName(refs.drivers, id, driverLabel),
    },
    {
      title: 'Отправка',
      dataIndex: 'departure_date',
      width: 105,
      render: v => v?.slice(0, 10) || '—',
      sorter: (a, b) => new Date(a.departure_date) - new Date(b.departure_date),
    },
    {
      title: 'Факт. прибытие',
      dataIndex: 'actual_arrival_date',
      width: 125,
      render: v => v?.slice(0, 10) || '—',
    },
    {
      title: 'Разгрузка',
      dataIndex: 'unloading_date',
      width: 105,
      render: v => v?.slice(0, 10) || '—',
    },
    {
      title: 'Дней хранения',
      dataIndex: 'storage_days',
      width: 115,
      render: v => v ?? '—',
      sorter: (a, b) => (a.storage_days || 0) - (b.storage_days || 0),
    },
    {
      title: '№ счёта ДТ',
      dataIndex: 'invoice_number_dt',
      width: 130,
      render: v => v ? <Tag color="blue">{v}</Tag> : '—',
    },
    {
      title: 'Ставка клиенту',
      dataIndex: 'client_rate',
      width: 130,
      render: v => v ? `${Number(v).toLocaleString()} ₽` : '—',
      sorter: (a, b) => (Number(a.client_rate) || 0) - (Number(b.client_rate) || 0),
    },
    {
      title: 'Местоположение',
      dataIndex: 'last_location',
      width: 200,
      render: (v, record) => (
        <Space direction="vertical" size={2}>
          <span style={{ fontSize: 12 }}>{v || '—'}</span>
          {record.last_parsed_at && (
            <span style={{ fontSize: 10, color: '#999' }}>
              {new Date(record.last_parsed_at).toLocaleString('ru')}
            </span>
          )}
        </Space>
      ),
    },
    {
      title: 'Действия',
      width: 120,
      fixed: 'right',
      render: (_, record) => (
        <Space>
          <Tooltip title="Обновить местоположение">
            <Button
              size="small"
              icon={<EnvironmentOutlined />}
              loading={!!trackingLoading[record.id]}
              onClick={() => handleTrack(record)}
              disabled={!record.container_number}
            />
          </Tooltip>
          <Tooltip title="Подробнее">
            <Button
              size="small"
              icon={<InfoCircleOutlined />}
              onClick={() => { setDetail(record); setDetailOpen(true) }}
            />
          </Tooltip>
          <Popconfirm
            title="Удалить перевозку?"
            description="Это действие нельзя отменить"
            onConfirm={() => handleDelete(record.id)}
            okText="Удалить"
            okButtonProps={{ danger: true }}
            cancelText="Отмена"
          >
            <Tooltip title="Удалить">
              <Button size="small" icon={<DeleteOutlined />} danger />
            </Tooltip>
          </Popconfirm>
        </Space>
      ),
    },
  ]

  return (
    <div>
      <Space style={{ marginBottom: 16, flexWrap: 'wrap' }}>
        <Input
          prefix={<SearchOutlined />}
          placeholder="Поиск по контейнеру, клиенту, № счёта"
          allowClear
          style={{ width: 320 }}
          onChange={e => setSearchText(e.target.value)}
        />
        <Select
          placeholder="Фильтр по клиенту"
          allowClear
          style={{ width: 200 }}
          onChange={setClientFilter}
          options={refs.clients.map(c => ({ value: c.id, label: clientLabel(c) }))}
        />
        <Button icon={<ReloadOutlined />} onClick={() => { loadRefs(); fetchShipments() }}>
          Обновить
        </Button>
      </Space>

      <Table
        dataSource={filtered}
        columns={columns}
        rowKey="id"
        loading={loading}
        size="small"
        scroll={{ x: 1800 }}
        pagination={{
          pageSize: 20,
          showSizeChanger: true,
          showTotal: total => `Всего: ${total} перевозок`,
        }}
      />

      {/* Модальное окно с деталями перевозки */}
      <Modal
        title={`Перевозка #${detail?.id}`}
        open={detailOpen}
        onCancel={() => setDetailOpen(false)}
        footer={null}
        width={820}
      >
        {detail && (
          <Descriptions bordered size="small" column={2}>
            <Descriptions.Item label="Клиент">
              {findName(refs.clients, detail.client_id, clientLabel)}
            </Descriptions.Item>
            <Descriptions.Item label="Перевозчик">
              {findName(refs.carriers, detail.carrier_id, carrierLabel)}
            </Descriptions.Item>
            <Descriptions.Item label="Маршрут">
              {buildRouteText(detail, refs.terminals)}
            </Descriptions.Item>
            <Descriptions.Item label="Водитель">
              {findName(refs.drivers, detail.driver_id, driverLabel)}
            </Descriptions.Item>
            <Descriptions.Item label="Контейнер">
              {detail.container_number || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Тип контейнера">
              {detail.container_type || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Трансконтейнер">
              {detail.is_transcontainer ? 'Да' : 'Нет'}
            </Descriptions.Item>
            <Descriptions.Item label="Ж/Д накладная">
              {detail.waybill_number || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Дата отправки">
              {detail.departure_date?.slice(0, 10) || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="План. прибытие">
              {detail.planned_arrival_date?.slice(0, 10) || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Факт. прибытие">
              {detail.actual_arrival_date?.slice(0, 10) || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Разгрузка">
              {detail.unloading_date?.slice(0, 10) || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Бесплатно до">
              {detail.free_storage_until?.slice(0, 10) || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Дней хранения">
              {detail.storage_days ?? '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Перевозчик с НДС">
              {detail.carrier_price_with_vat
                ? `${Number(detail.carrier_price_with_vat).toLocaleString()} ₽` : '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Итого затраты">
              {detail.total_cost
                ? `${Number(detail.total_cost).toLocaleString()} ₽` : '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Ставка клиенту">
              {detail.client_rate
                ? `${Number(detail.client_rate).toLocaleString()} ₽` : '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Доход">
              {detail.income
                ? `${Number(detail.income).toLocaleString()} ₽` : '—'}
            </Descriptions.Item>
            <Descriptions.Item label="№ счёта ДТ">
              {detail.invoice_number_dt
                ? <Tag color="blue">{detail.invoice_number_dt}</Tag> : '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Дата счёта">
              {detail.invoice_dt_date?.slice(0, 10) || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="№ С/Ф перевозчика">
              {detail.carrier_invoice_number || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Дата С/Ф">
              {detail.carrier_invoice_date?.slice(0, 10) || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Местоположение" span={2}>
              {detail.last_location || '—'}
            </Descriptions.Item>
            <Descriptions.Item label="Примечания" span={2}>
              {detail.notes || '—'}
            </Descriptions.Item>
          </Descriptions>
        )}
      </Modal>
    </div>
  )
}
