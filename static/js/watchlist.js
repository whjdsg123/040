let priceHistoryChart = null;
let currentProductId = null;

document.addEventListener('DOMContentLoaded', function() {
    loadWatchlist();
    
    const urlParams = new URLSearchParams(window.location.search);
    const productId = urlParams.get('product');
    if (productId) {
        currentProductId = productId;
    }
});

async function loadWatchlist() {
    try {
        const response = await fetch('/api/watched');
        const data = await response.json();
        
        if (data.success) {
            if (!data.data || data.data.length === 0) {
                document.getElementById('emptyState').style.display = 'flex';
                document.getElementById('watchlistSection').style.display = 'none';
            } else {
                document.getElementById('emptyState').style.display = 'none';
                document.getElementById('watchlistSection').style.display = 'block';
                renderWatchlist(data.data);
            }
        } else {
            console.error('Load watchlist error:', data.error);
        }
    } catch (error) {
        console.error('Load watchlist error:', error);
    }
}

function renderWatchlist(items) {
    const tableBody = document.getElementById('watchlistTable');
    
    let html = '';
    
    items.forEach(item => {
        const product = item.product || {};
        const platformName = product.platform === 'jd' ? '京东' : 
                            product.platform === 'tmall' ? '天猫' : '未知';
        const platformClass = product.platform === 'jd' ? 'platform-jd' : 
                              product.platform === 'tmall' ? 'platform-tmall' : '';
        
        const currentPrice = product.price;
        const targetPrice = item.target_price;
        
        let priceStatus = '';
        let priceStatusClass = '';
        
        if (currentPrice && targetPrice) {
            if (currentPrice <= targetPrice) {
                priceStatus = '✓ 已达到目标价';
                priceStatusClass = 'text-success';
            } else {
                const diff = ((currentPrice - targetPrice) / targetPrice) * 100;
                priceStatus = `高于目标价 ${diff.toFixed(1)}%`;
                priceStatusClass = 'text-danger';
            }
        }
        
        const createdDate = item.created_at ? new Date(item.created_at).toLocaleDateString('zh-CN') : '-';
        
        html += `
            <tr>
                <td>
                    <div class="d-flex align-items-center">
                        ${product.image_url ? `
                            <img src="${product.image_url}" alt="" style="width: 60px; height: 60px; object-fit: contain; margin-right: 15px;"
                                 onerror="this.src='data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%2260%22 height=%2260%22><rect fill=%22%23ddd%22 width=%2260%22 height=%2260%22/></svg>'">
                        ` : ''}
                        <div>
                            <div class="fw-bold text-truncate" style="max-width: 300px;">
                                ${product.title || '未知商品'}
                            </div>
                            ${item.notes ? `<small class="text-muted">备注: ${item.notes}</small>` : ''}
                        </div>
                    </div>
                </td>
                <td>
                    <span class="badge ${platformClass}">${platformName}</span>
                </td>
                <td>
                    <div class="fw-bold text-danger">
                        ¥${currentPrice ? currentPrice.toFixed(2) : '-'}
                    </div>
                    ${priceStatus ? `<small class="${priceStatusClass}">${priceStatus}</small>` : ''}
                </td>
                <td>
                    ${targetPrice ? `¥${targetPrice.toFixed(2)}` : '-'}
                </td>
                <td>
                    <button class="btn btn-sm btn-outline-primary" 
                            onclick="showPriceHistory('${item.product_id}', '${product.title}', '${product.platform}', ${currentPrice})">
                        查看趋势
                    </button>
                </td>
                <td>
                    ${createdDate}
                </td>
                <td>
                    <button class="btn btn-sm btn-outline-danger" 
                            onclick="removeFromWatchlist('${item.product_id}')">
                        取消关注
                    </button>
                </td>
            </tr>
        `;
    });
    
    tableBody.innerHTML = html;
}

async function showPriceHistory(productId, title, platform, currentPrice) {
    if (!productId) {
        alert('商品ID无效');
        return;
    }
    
    currentProductId = productId;
    
    const modal = new bootstrap.Modal(document.getElementById('priceHistoryModal'));
    document.getElementById('modalProductTitle').textContent = title || '价格历史趋势';
    
    const platformName = platform === 'jd' ? '京东' : 
                        platform === 'tmall' ? '天猫' : '未知';
    document.getElementById('modalPlatform').textContent = platformName;
    document.getElementById('modalCurrentPrice').textContent = currentPrice ? `¥${currentPrice.toFixed(2)}` : '-';
    
    modal.show();
    
    await loadPriceHistory(productId);
}

async function loadPriceHistory(productId, days = 30) {
    try {
        const response = await fetch(`/api/price-history/${productId}?days=${days}`);
        const data = await response.json();
        
        if (data.success) {
            renderPriceHistoryChart(data.data.history);
        } else {
            console.error('Load price history error:', data.error);
        }
    } catch (error) {
        console.error('Load price history error:', error);
    }
}

function renderPriceHistoryChart(history) {
    const ctx = document.getElementById('priceHistoryChart').getContext('2d');
    
    if (priceHistoryChart) {
        priceHistoryChart.destroy();
    }
    
    if (!history || history.length === 0) {
        ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
        ctx.fillStyle = '#6c757d';
        ctx.font = '16px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('暂无价格历史数据', ctx.canvas.width / 2, ctx.canvas.height / 2);
        return;
    }
    
    const labels = [];
    const prices = [];
    let minPrice = Infinity;
    
    history.forEach(item => {
        labels.push(item.price_date);
        prices.push(item.price);
        if (item.price < minPrice) {
            minPrice = item.price;
        }
    });
    
    document.getElementById('modalLowestPrice').textContent = `¥${minPrice.toFixed(2)}`;
    
    priceHistoryChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: '价格 (¥)',
                data: prices,
                fill: true,
                backgroundColor: 'rgba(13, 110, 253, 0.1)',
                borderColor: 'rgba(13, 110, 253, 1)',
                borderWidth: 2,
                tension: 0.3,
                pointRadius: 4,
                pointHoverRadius: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return `¥${context.parsed.y.toFixed(2)}`;
                        }
                    }
                }
            },
            scales: {
                y: {
                    beginAtZero: false,
                    title: {
                        display: true,
                        text: '价格 (¥)'
                    },
                    ticks: {
                        callback: function(value) {
                            return '¥' + value.toFixed(0);
                        }
                    }
                },
                x: {
                    title: {
                        display: true,
                        text: '日期'
                    }
                }
            }
        }
    });
}

async function removeFromWatchlist(productId) {
    if (!confirm('确定要取消关注此商品吗？')) {
        return;
    }
    
    try {
        const response = await fetch(`/api/watched/${productId}`, {
            method: 'DELETE'
        });
        
        const data = await response.json();
        
        if (data.success) {
            alert('已取消关注');
            loadWatchlist();
        } else {
            alert('取消关注失败: ' + data.error);
        }
    } catch (error) {
        console.error('Remove watch error:', error);
        alert('取消关注出错，请稍后重试');
    }
}

async function refreshAllPrices() {
    if (!confirm('确定要刷新所有关注商品的价格吗？')) {
        return;
    }
    
    alert('价格刷新功能需要启动爬虫任务，正在处理中...');
    
    loadWatchlist();
}

async function submitAddWatch() {
    const productId = document.getElementById('newWatchProductId').value;
    const targetPrice = document.getElementById('newWatchTargetPrice').value;
    const notes = document.getElementById('newWatchNotes').value;
    
    if (!productId) {
        alert('请输入商品ID');
        return;
    }
    
    try {
        const response = await fetch('/api/watched', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                product_id: productId,
                target_price: targetPrice ? parseFloat(targetPrice) : null,
                notes: notes
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            alert('添加关注成功！');
            const modal = bootstrap.Modal.getInstance(document.getElementById('addWatchModal'));
            modal.hide();
            loadWatchlist();
        } else {
            alert('添加失败: ' + data.error);
        }
    } catch (error) {
        console.error('Add watch error:', error);
        alert('添加出错，请稍后重试');
    }
}
