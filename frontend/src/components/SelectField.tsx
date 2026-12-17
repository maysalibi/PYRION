import React from "react";

interface SelectFieldProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  children: React.ReactNode;
  wrapperClassName?: string;
}

export const SelectField: React.FC<SelectFieldProps> = ({
  children,
  className = "",
  wrapperClassName = "",
  ...rest
}) => (
  <div className={`relative inline-flex items-center max-w-full ${wrapperClassName}`}>
    <select
      {...rest}
      className={`h-9 px-3 rounded-lg bg-[#151622] border border-[#2E3042] text-xs text-[#F5EBDD] focus:outline-none focus:border-[#C9B8E8] transition-colors whitespace-nowrap truncate max-w-full cursor-pointer ${className}`}
    >
      {children}
    </select>
  </div>
);
