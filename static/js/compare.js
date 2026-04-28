let barChart = null;
let pieChart = null;
let matchedGroups = [];

document.addEventListener('DOMContentLoaded', function() {
    const compareForm = document.getElementById('compareForm');
    if (compareForm) {
        compareForm.addEventListener('submit', handleCompare);
    }
});

async function handleCompare(e) {
    e.preventDefault();
    
    const keyword = document.getElementById('compareKeyword').value.trim();
    const threshold = document.getElementById('matchThreshold').value;
    
    if (!keyword) {
        alert('请输入商品关键词');
        return;
    }
    
    document.getElementById('loadingSection').style.display = 'block';
    document.getElementById('resultsSection').style.display = 'none';
    
    try {
        const response = await fetch('/api/products/match', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                keyword: keyword,
                threshold: parseInt(threshold)
            })
        });
        
        const data = await response.json();
        
        document.getElementById('loadingSection').style.display = 'none';
        
        if (data.success) {
            matchedGroups = data.data.matched_groups;
            document.getElementById('resultsSection').style.display = 'block';
            updateStats(data.data);
            renderMatchedGroups(data.data.matched_groups);
            renderCharts(data.data.matched_groups);
        } else {
            alert('匹配失败: ' + data.error);
        }
    } catch (error) {
        console.error('Compare error:', error);
        document.getElementById('loadingSection').style.display = 'none';
        alert('匹配出错，请稍后重试');
    }
}

function updateStats(data) {
    document.getElementById('totalProducts').textContent = data.total_products || 0;
    document.getElementById('totalGroups').textContent = data.total_groups || 0;
    
    if (data.matched_groups && data.matched_groups.length > 0) {
        let totalDiffPercent = 0;
        let minPrice = Infinity;
        let count = 0;
        
        data.matched_groups.forEach(group => {
            if (group.max_price > 0 && group.min_price > 0) {
                const diff = ((group.max_price - group.min_price) / group.min_price) * 100;
                totalDiffPercent += diff;
                count++;
                
                if (group.min_price < minPrice) {
                    minPrice = group.min_price;
                }
            }
        });
        
        if (count > 0) {
            document.getElementById('avgPriceDiff').textContent = (totalDiffPercent / count).toFixed(1) + '%';
        }
        
        if (minPrice < Infinity) {
            document.getElementById('lowestPrice').textContent = '¥' + minPrice.toFixed(2);
        }
    }
}

function renderMatchedGroups(groups) {
    const container = document.getElementById('matchedGroups');
    
    if (!groups || groups.length === 0) {
        container.innerHTML = `
            <div class="text-center py-5">
                <div class="display-4 text-muted mb-3">🔍</div>
                <h4 class="text-muted">暂无匹配结果</h4>
                <p class="text-muted">请尝试调整匹配阈值或搜索关键词</p>
            </div>
        `;
        return;
    }
    
    let html = '';
    
    groups.forEach((group, index) => {
        const hasMultiplePlatforms = group.platforms && group.platforms.length > 1;
        const priceDiff = group.max_price > 0 && group.min_price > 0 
            ? ((group.max_price - group.min_price) / group.min_price * 100).toFixed(1)
            : 0;
        
        html += `
            <div class="accordion-item">
                <h2 class="accordion-header" id="heading${index}">
                    <button class="accordion-button ${index === 0 ? '' : 'collapsed'}" type="button" 
                            data-bs-toggle="collapse" data-bs-target="#collapse${index}"
                            aria-expanded="${index === 0}" aria-controls="collapse${index}">
                        <div class="d-flex justify-content-between align-items-center w-100 pe-3">
                            <div>
                                <h6 class="mb-1">${group.match_key || '未命名商品'}</h6>
                                <small class="text-muted">
                                    ${group.brand ? `品牌: ${group.brand}` : ''}
                                    ${group.model ? ` | 型号: ${group.model}` : ''}
                                </small>
                            </div>
                            <div class="text-end">
                                <div class="fw-bold text-danger">¥${group.min_price.toFixed(2)} - ¥${group.max_price.toFixed(2)}</div>
                                <small class="text-muted">
                                    ${group.products.length} 个商品
                                    ${hasMultiplePlatforms ? '<span class="badge bg-success ms-2">多平台</span>' : ''}
                                    ${priceDiff > 0 ? `<span class="badge bg-warning ms-2">价差 ${priceDiff}%</span>` : ''}
                                </small>
                            </div>
                        </div>
                    </button>
                </h2>
                <div id="collapse${index}" class="accordion-collapse collapse ${index === 0 ? 'show' : ''}"
                     aria-labelledby="heading${index}">
                    <div class="accordion-body">
                        <div class="table-responsive">
                            <table class="table table-hover">
                                <thead>
                                    <tr>
                                        <th>平台</th>
                                        <th>商品</th>
                                        <th>价格</th>
                                        <th>销量</th>
                                        <th>店铺</th>
                                        <th>操作</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${group.products.map((product, pIndex) => {
                                        const isLowest = product.price === group.min_price;
                                        const platformName = product.platform === 'jd' ? '京东' : '天猫';
                                        const platformClass = product.platform === 'jd' ? 'platform-jd' : 'platform-tmall';
                                        
                                        return `
                                            <tr ${isLowest ? 'class="table-success"' : ''}>
                                                <td>
                                                    <span class="badge ${platformClass}">${platformName}</span>
                                                </td>
                                                <td>
                                                    <div style="max-width: 300px;" class="text-truncate" title="${product.title}">
                                                        ${product.title || '未知商品'}
                                                    </div>
                                                </td>
                                                <td>
                                                    <div class="fw-bold ${isLowest ? 'text-success' : 'text-danger'}">
                                                        ¥${product.price ? product.price.toFixed(2) : '-'}
                                                        ${isLowest ? '<span class="lowest-price ms-1">最低价</span>' : ''}
                                                    </div>
                                                    ${product.original_price ? `
                                                        <small class="original-price">¥${product.original_price.toFixed(2)}</small>
                                                    ` : ''}
                                                </td>
                                                <td>${formatSales(product.sales)}</td>
                                                <td>
                                                    <div class="text-truncate" style="max-width: 150px;" title="${product.shop}">
                                                        ${product.shop || '-'}
                                                    </div>
                                                </td>
                                                <td>
                                                    <a href="${product.product_url}" target="_blank" class="btn btn-sm btn-primary">
                                                        去购买
                                                    </a>
                                                    <button class="btn btn-sm btn-outline-success ms-1" 
                                                            onclick="addToWatchlist('${product.product_id}')">
                                                        关注
                                                    </button>
                                                </td>
                                            </tr>
                                        `;
                                    }).join('')}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
        `;
    });
    
    container.innerHTML = html;
}

function renderCharts(groups) {
    if (!groups || groups.length === 0) return;
    
    if (barChart) {
        barChart.destroy();
    }
    if (pieChart) {
        pieChart.destroy();
    }
    
    const barCtx = document.getElementById('barChart').getContext('2d');
    const pieCtx = document.getElementById('pieChart').getContext('2d');
    
    const labels = [];
    const minPrices = [];
    const maxPrices = [];
    const avgPrices = [];
    
    const platformCounts = {
        jd: 0,
        tmall: 0
    };
    
    groups.slice(0, 8).forEach(group => {
        labels.push(group.match_key?.substring(0, 12) || '商品');
        minPrices.push(group.min_price);
        maxPrices.push(group.max_price);
        avgPrices.push(group.avg_price);
        
        group.products.forEach(p => {
            if (p.platform === 'jd') platformCounts.jd++;
            if (p.platform === 'tmall') platformCounts.tmall++;
        });
    });
    
    barChart = new Chart(barCtx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [
                {
                    label: '最低价格',
                    data: minPrices,
                    backgroundColor: 'rgba(25, 135, 84, 0.7)',
                    borderColor: 'rgba(25, 135, 84, 1)',
                    borderWidth: 1
                },
                {
                    label: '平均价格',
                    data: avgPrices,
                    backgroundColor: 'rgba(13, 110, 253, 0.7)',
                    borderColor: 'rgba(13, 110, 253, 1)',
                    borderWidth: 1
                },
                {
                    label: '最高价格',
                    data: maxPrices,
                    backgroundColor: 'rgba(220, 53, 69, 0.7)',
                    borderColor: 'rgba(220, 53, 69, 1)',
                    borderWidth: 1
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'top',
                },
                title: {
                    display: true,
                    text: '各商品价格对比'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: '价格 (¥)'
                    }
                }
            }
        }
    });
    
    pieChart = new Chart(pieCtx, {
        type: 'doughnut',
        data: {
            labels: ['京东', '天猫'],
            datasets: [{
                data: [platformCounts.jd, platformCounts.tmall],
                backgroundColor: [
                    'rgba(228, 57, 60, 0.7)',
                    'rgba(255, 0, 54, 0.7)'
                ],
                borderColor: [
                    'rgba(228, 57, 60, 1)',
                    'rgba(255, 0, 54, 1)'
                ],
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                },
                title: {
                    display: true,
                    text: '平台分布'
                }
            }
        }
    });
}

function formatSales(sales) {
    if (!sales) return '-';
    if (sales >= 10000) {
        return (sales / 10000).toFixed(1) + '万+';
    }
    return sales.toString() + '+';
}

function addToWatchlist(productId) {
    if (!productId) {
        alert('商品ID无效');
        return;
    }
    
    const modal = new bootstrap.Modal(document.getElementById('addWatchModal'));
    document.getElementById('newWatchProductId').value = productId;
    modal.show();
}

async function submitAddWatch() {
    const productId = document.getElementById('newWatchProductId').value;
    const targetPrice = document.getElementById('newWatchTargetPrice').value;
    const notes = document.getElementById('newWatchNotes').value;
    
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
        } else {
            alert('添加失败: ' + data.error);
        }
    } catch (error) {
        console.error('Add watch error:', error);
        alert('添加出错，请稍后重试');
    }
}
