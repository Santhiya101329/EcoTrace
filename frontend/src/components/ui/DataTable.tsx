import React from 'react';

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => React.ReactNode;
  className?: string;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  data: T[];
  rowKey: (row: T) => string;
  emptyMessage?: string;
}

export function DataTable<T>({
  columns,
  data,
  rowKey,
  emptyMessage = 'No records found.',
}: DataTableProps<T>) {
  if (!data.length) {
    return (
      <div className="text-center py-10 text-sm text-eco-muted border border-dashed border-eco-border rounded-[12px]">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div className="overflow-x-auto -mx-2 px-2">
      <table className="w-full text-left border-collapse min-w-[640px]">
        <thead>
          <tr className="border-b border-eco-border">
            {columns.map((col) => (
              <th
                key={col.key}
                className={`py-3 px-3 text-xs font-bold uppercase tracking-wider text-eco-muted ${col.className || ''}`}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-eco-border/70">
          {data.map((row) => (
            <tr key={rowKey(row)} className="hover:bg-eco-bg/60 transition-colors">
              {columns.map((col) => (
                <td key={col.key} className={`py-3.5 px-3 text-sm text-eco-dark align-middle ${col.className || ''}`}>
                  {col.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
