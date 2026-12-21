const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });

/** Salaries in the domain model are monthly amounts with no currency attached. */
export const formatSalary = (value: number) => number.format(value);
export const formatNumber = (value: number) => number.format(value);
export const formatPercent = (value: number) => `${number.format(value)}%`;
