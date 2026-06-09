import { useState, useEffect, useCallback } from 'react'
import { Table, Tag, Button, Select, Space, message, Input } from 'antd'
import { ReloadOutlined, SearchOutlined } from '@ant-design/icons'
import api from '../api/axios'

const paymentColors = { paid: 'green', pending: 'gold', overdue: 'red' }
const paymentLabels = { paid: 'Оплачено', pending: 'Ожидается', overdue: 'Задолженность' }

export default function InvoicesTable() {
  const [invoices, setInvoices]   = useState([])
  const [loading, setLoading]     = useState(false)
  const [searchText, setSearchText] = useState('')
  const [paymentFilter, setPaymentFilter] = useState(null)

  const fetchInvoices = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/api/orders')
      setInvoices(res.data)
    } catch {
      message.error('Ошибка загрузки счетов-фактур')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { fetchInvoices() }, [fetchInvoices])

  const handlePaymentChange = async (invoiceId, value) => {
    try {
      await api.patch(`/api/orders/${invoiceId}`, { payment_status: value })
      message.success('Статус оплаты обновлён')
      setInvoices(prev =>
        prev.map(inv => inv.id === invoiceId ? { ...inv, payment_status: value } : inv)
      )
    } catch {
      message.error('Ошибка обновления статуса')
    }
  }

  const filtered = invoices.filter(inv => {
    const matchSearch = !searchText ||
      inv.invoice_number?.toLowerCase().includes(searchText.toLowerCase()) ||
      inv.client_name?.toLowerCase().includes(searchText.toLowerCase())
    const matchPayment = !paymentFilter || inv.payment_status === paymentFilter
    return matchSearch && matchPayment
  })

  const columns = [
    {
      title: '№ счёта',
      dataIndex: 'invoice_number',
      width: 160,
      render: v => <strong>{v}</strong>,
      sorter: (a, b) => a.invoice_number.localeCompare(b.invoice_number),
    },
    {
      title: 'Дата счёта',
      dataIndex: 'invoice_date',
      width: 120,
      render: v => v?.slice(0, 10) || '—',
      sorter: (a, b) => new Date(a.invoice_date) - new Date(b.invoice_date),
    },
    {
      title: 'Клиент',
      dataIndex: 'client_name',
      width: 200,
      render: v => v || '—',
    },
    {
      title: 'Сумма',
      dataIndex: 'total_amount',
      width: 140,
      render: v => v ? `${Number(v).toLocaleString()} ₽` : '—',
      sorter: (a, b) => (Number(a.total_amount) || 0) - (Number(b.total_amount) || 0),
    },
    {
      title: 'Статус оплаты',
      dataIndex: 'payment_status',
      width: 180,
      render: (val, record) => (
        <Select
          value={val}
          size="small"
          style={{ width: 160 }}
          onChange={v => handlePaymentChange(record.id, v)}
          options={[
            { value: 'paid',    label: <Tag color="green">Оплачено</Tag> },
            { value: 'pending', label: <Tag color="gold">Ожидается</Tag> },
            { value: 'overdue', label: <Tag color="red">Задолженность</Tag> },
          ]}
        />
      ),
    },
    {
      title: 'Дата создания',
      dataIndex: 'created_at',
      width: 160,
      render: v => v ? new Date(v).toLocaleString('ru') : '—',
      sorter: (a, b) => new Date(a.created_at) - new Date(b.created_at),
    },
  ]

  return (
    <div>
      <Space style={{ marginBottom: 16, flexWrap: 'wrap' }}>
        <Input
          prefix={<SearchOutlined />}
          placeholder="Поиск по № счёта или клиенту"
          allowClear
          style={{ width: 280 }}
          onChange={e => setSearchText(e.target.value)}
        />
        <Select
          placeholder="Статус оплаты"
          allowClear
          style={{ width: 160 }}
          onChange={setPaymentFilter}
          options={[
            { value: 'paid',    label: 'Оплачено' },
            { value: 'pending', label: 'Ожидается' },
            { value: 'overdue', label: 'Задолженность' },
          ]}
        />
        <Button icon={<ReloadOutlined />} onClick={fetchInvoices}>
          Обновить
        </Button>
      </Space>

      <Table
        dataSource={filtered}
        columns={columns}
        rowKey="id"
        loading={loading}
        size="small"
        scroll={{ x: 1000 }}
        pagination={{
          pageSize: 20,
          showSizeChanger: true,
          showTotal: total => `Всего: ${total} счетов`,
        }}
        rowClassName={record => {
          if (record.payment_status === 'overdue') return 'row-overdue'
          if (record.payment_status === 'paid')    return 'row-paid'
          return ''
        }}
      />
    </div>
  )
}
