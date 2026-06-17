export interface SearchResult {
    id_: string;
    name: string;
    symbol: string;
    country: string;
    exchange: string;
    product: string;
}

export interface PriceDataPoint {
    date: string;
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
    currency: string;
}

export interface AssetData {
    symbol: string;
    data: PriceDataPoint[];
    color: string;
}

export interface ChartData {
    labels: string[];
    datasets: {
        label: string;
        data: (number | null)[];
        borderColor: string;
        backgroundColor: string;
        fill: boolean;
        tension: number;
    }[];
}