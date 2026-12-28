import React from 'react';

interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label: string;
  options: { value: string; label: string }[] | readonly string[];
  error?: string;
  placeholder?: string;
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  ({ label, options, error, placeholder, id, className = '', ...props }, ref) => {
    const selectId = id || `select-${label.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
    return (
      <div className="space-y-1.5">
        <label htmlFor={selectId} className="block text-sm font-semibold text-eco-dark">
          {label}
          {props.required && <span className="text-eco-danger ml-1" aria-hidden="true">*</span>}
        </label>
        <select
          ref={ref}
          id={selectId}
          aria-invalid={Boolean(error)}
          className={`w-full h-11 px-4 rounded-[12px] border bg-white text-eco-dark transition-colors focus:border-eco-primary focus:outline-none ${
            error ? 'border-eco-danger' : 'border-eco-border'
          } ${className}`}
          {...props}
        >
          {placeholder && <option value="">{placeholder}</option>}
          {options.map((opt) => {
            const val = typeof opt === 'string' ? opt : opt.value;
            const lbl = typeof opt === 'string' ? opt : opt.label;
            return (
              <option key={val} value={val}>
                {lbl}
              </option>
            );
          })}
        </select>
        {error && (
          <p className="text-xs font-medium text-eco-danger" role="alert">
            {error}
          </p>
        )}
      </div>
    );
  }
);

Select.displayName = 'Select';
