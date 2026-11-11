import { useState } from 'react'
import {
  createPaginatedRowModel,
  createSortedRowModel,
  flexRender,
  rowPaginationFeature,
  rowSortingFeature,
  tableFeatures,
  useTable,
  type ColumnDef,
  type PaginationState,
  type RowData,
  type SortingState,
} from '@tanstack/react-table'
import { ChevronDown, ChevronLeft, ChevronRight, ChevronUp, ChevronsUpDown } from 'lucide-react'

// Generic table engine for the dashboard (issue #46): sorting plus client-side
// pagination on top of the fully loaded datasets, wrapped in the existing
// .table-card styling so no view changes appearance.

const features = tableFeatures({
  rowSortingFeature,
  sortedRowModel: createSortedRowModel(),
  rowPaginationFeature,
  paginatedRowModel: createPaginatedRowModel(),
})

export type Features = typeof features

type TableOptions<TData extends RowData> = {
  columns: ColumnDef<Features, TData, any>[]
  data: TData[]
  getRowId?: (row: TData, index: number) => string
  initialSorting?: SortingState
  pageSize?: number
  paginate?: boolean
}

// Shared sorting + pagination state. Exported so non-<table> layouts (e.g. the
// findings report card list) reuse the same engine as DataTable.
export function useDataTable<TData extends RowData>({
  columns,
  data,
  getRowId,
  initialSorting = [],
  pageSize = 10,
  paginate = true,
}: TableOptions<TData>) {
  const [sorting, setSorting] = useState<SortingState>(initialSorting)
  const [pagination, setPagination] = useState<PaginationState>({
    pageIndex: 0,
    // When pagination is off, the whole dataset is one page.
    pageSize: paginate ? pageSize : Number.MAX_SAFE_INTEGER,
  })

  return useTable({
    features,
    columns,
    data,
    getRowId,
    state: { sorting, pagination },
    onSortingChange: setSorting,
    onPaginationChange: setPagination,
  })
}

export type DataTableInstance<TData extends RowData> = ReturnType<typeof useDataTable<TData>>

export function TablePager<TData extends RowData>({ table, total }: { table: DataTableInstance<TData>; total: number }) {
  const pageCount = table.getPageCount()
  return (
    <div className="table-footer">
      <span className="result-count">{total} record{total === 1 ? '' : 's'}</span>
      {pageCount > 1 && <div className="table-pager">
        <button type="button" disabled={!table.getCanPreviousPage()} onClick={() => table.previousPage()}>
          <ChevronLeft size={13}/>Prev
        </button>
        <span>Page {table.state.pagination.pageIndex + 1} of {pageCount}</span>
        <button type="button" disabled={!table.getCanNextPage()} onClick={() => table.nextPage()}>
          Next<ChevronRight size={13}/>
        </button>
      </div>}
    </div>
  )
}

type DataTableProps<TData extends RowData> = TableOptions<TData> & {
  emptyState?: React.ReactNode
  onRowClick?: (row: TData) => void
  className?: string
}

export default function DataTable<TData extends RowData>({
  emptyState,
  onRowClick,
  className = '',
  ...options
}: DataTableProps<TData>) {
  const table = useDataTable(options)
  const rows = table.getRowModel().rows
  const paginate = options.paginate ?? true

  return (
    <div className={`table-card ${className}`.trim()}>
      {rows.length === 0 && emptyState
        ? emptyState
        : <table>
            <thead>
              {table.getHeaderGroups().map(group => (
                <tr key={group.id}>
                  {group.headers.map(header => {
                    const sorted = header.column.getIsSorted()
                    return (
                      <th key={header.id}>
                        {header.column.getCanSort() && !header.isPlaceholder
                          ? <button
                              type="button"
                              className={`th-sort ${sorted ? 'sort-active' : ''}`}
                              onClick={header.column.getToggleSortingHandler()}
                            >
                              <span>{flexRender(header.column.columnDef.header, header.getContext())}</span>
                              {sorted === 'asc' ? <ChevronUp size={11}/>
                                : sorted === 'desc' ? <ChevronDown size={11}/>
                                : <ChevronsUpDown size={11} className="sort-idle"/>}
                            </button>
                          : header.isPlaceholder ? null
                          : flexRender(header.column.columnDef.header, header.getContext())}
                      </th>
                    )
                  })}
                </tr>
              ))}
            </thead>
            <tbody>
              {rows.map(row => (
                <tr
                  key={row.id}
                  onClick={onRowClick ? () => onRowClick(row.original) : undefined}
                >
                  {row.getAllCells().map(cell => (
                    <td key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>}
      {paginate && rows.length > 0 && <TablePager table={table} total={options.data.length}/>}
    </div>
  )
}
