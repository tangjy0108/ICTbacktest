config = {
    'logging': {
        'order_submission': True,
        'order_cancellation': True,
        'order_execution': True,
        'position_opened': True,
        'position_increased': True,
        'position_reduced': True,
        'position_closed': True,
        'shorter_period_candles': False,
        'trading_candles': True,
        'balance_update': True,
    },
    'exchanges': {
        # Binance Futures taker fee: 0.04%
        'Binance Futures': {
            'fee': 0.0004,
            'type': 'futures',
            'futures_leverage_mode': 'cross',
            'futures_leverage': 1,
            'balance': 10000,
        },
    },
    'env': {
        'metrics': {
            'sharpe_ratio': True,
            'calmar_ratio': True,
            'sortino_ratio': True,
            'omega_ratio': False,
            'serenity_index': False,
            'smart_sharpe': False,
            'smart_sortino': False,
        },
        # Warmup candles needed for SMA(50) + buffer
        'warmup_candles_num': 210,
    }
}
