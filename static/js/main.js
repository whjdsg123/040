let currentTaskId = null;
let matchedResults = [];
let priceChart = null;

document.addEventListener('DOMContentLoaded', function() {
    const mainSearchForm = document.getElementById('mainSearchForm');
    if (mainSearchForm) {
        mainSearchForm.addEventListener('submit', handleMainSearch);
    }
});

async function handleMainSearch(e) {
    e.preventDefault();
    
    const keyword = document.getElementById('mainKeyword').value.trim();
    if (!keyword) {
        alert('请输入搜索关键词');
        return;
    }
    
    const platforms = [];
    if (document.getElementById('platformJd').checked) platforms.push('jd');
    if (document.getElementById('platformTmall').checked) platforms.push('tmall');
    
    if (platforms.length === 0) {
        alert('请至少选择一个平台');
        return;
    }
    
    try {
        const response = await fetch('/api/search', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                keyword: keyword,
                platforms: platforms,
                page_limit: 2
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            currentTaskId = data.task_id;
            document.getElementById('resultsSection').style.display = 'block';
            updateTaskStatus(currentTaskId);
            pollTaskStatus(currentTaskId);
        } else {
            alert('启动搜索失败: ' + data.error);
        }
    } catch (error) {
        console.error('Search error:', error);
        alert('搜索出错，请稍后重试');
    }
}

function updateTaskStatus(taskId) {
    const statusDiv = document.getElementById('taskStatus');
    statusDiv.innerHTML = `
        <div class="d-flex align-items-center">
            <div class="spinner-border spinner-border-sm me-3" role="status"></div>
            <span>正在搜索商品，请稍候...</span>
        </div>
    `;
    statusDiv.className = 'alert alert-info';
}

async function pollTaskStatus(taskId) {
    const pollInterval = 2000;
    
    const poll = async () => {
        try {
            const response = await fetch(`/api/tasks/${taskId}`);
            const data = await response.json();
            
            if (data.success) {
                const task = data.task;
                updateStatusDisplay(task);
                
                if (task.status === 'completed') {
                    await loadMatchedProducts();
                } else if (task.status === 'failed') {
                    const statusDiv = document.getElementById('taskStatus');
                    statusDiv.innerHTML = `<div class="text-danger">搜索失败: ${task.message}</div>`;
                    statusDiv.className = 'alert alert-danger';
                } else {
                    setTimeout(poll, pollInterval);
                }
            }
        } catch (error) {
            console.error('Polling error:', error);
            setTimeout(poll, pollInterval);
        }
    };
    
    poll();
}

function updateStatusDisplay(task) {
    const statusDiv = document.getElementById('taskStatus');
    
    if (task.status === 'pending') {
        statusDiv.innerHTML = `
            <div class="d-flex align-items-center">
                <div class="spinner-border spinner-border-sm me-3" role="status"></div>
                <span>${task.message}</span>
            </div>
        `;
        statusDiv.className = 'alert alert-info';
    } else if (task.status === 'running') {
        statusDiv.innerHTML = `
            <div class="d-flex align-items-center">
                <div class="spinner-border spinner-border-sm me-3" role="status"></div>
                <span>${task.message}</span>
            </div>
        `;
        statusDiv.className = 'alert alert-info';
    } else if (task.status === 'completed') {
        statusDiv.innerHTML = `
            <div class="text-success">
                <span class="me-2">✅</span>搜索完成！
            </div>
        `;
        statusDiv.className = 'alert alert-success';
    }
}

async function loadMatchedProducts() {
    const keyword = document.getElementById('mainKeyword').value.trim();
    
    try {
        const response = await fetch('/api/products/match', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                keyword: keyword,
                threshold: 70
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            matchedResults = data.data.matched_groups;
            renderMatchedResults(matchedResults);
        } else {
            console.error('Match error:', data.error);
        }
    } catch (error) {
        console.error('Load matched products error:', error);
    }
}

function renderMatchedResults(groups) {
    const container = document.getElementById('matchedResults');
    
    if (!groups || groups.length === 0) {
        container.innerHTML = `
            <div class="col-12 text-center py-5">
                <div class="display-4 text-muted mb-3">📦</div>
                <h4 class="text-muted">暂无匹配结果</h4>
                <p class="text-muted">请尝试调整搜索关键词</p>
            </div>
        `;
        return;
    }
    
    let html = '';
    
    groups.slice(0, 10).forEach((group, index) => {
        const hasMultiplePlatforms = group.platforms && group.platforms.length > 1;
        
        html += `
            <div class="col-12 mb-4 fade-in">
                <div class="card">
                    <div class="card-body">
                        <div class="d-flex justify-content-between align-items-start mb-3">
                            <div>
                                <h5 class="card-title mb-1">${group.match_key || '未命名商品'}</h5>
                                ${group.brand ? `<small class="text-muted">品牌: ${group.brand}</small>` : ''}
                                ${group.model ? `<small class="text-muted ms-3">型号: ${group.model}</small>` : ''}
                            </div>
                            <div class="text-end">
                                <div class="price-text">¥${group.min_price.toFixed(2)} - ¥${group.max_price.toFixed(2)}</div>
                                <small class="text-muted">共 ${group.products.length} 个商品</small>
                                ${hasMultiplePlatforms ? '<span class="badge bg-success ms-2">多平台</span>' : ''}
                            </div>
                        </div>
                        
                        <div class="row">
                            ${group.products.map(product => renderProductCard(product)).join('')}
                        </div>
                        
                        <div class="mt-3">
                            <button class="btn btn-sm btn-outline-primary" onclick="showProductDetail('${group.match_key}')">
                                查看详情
                            </button>
                            <button class="btn btn-sm btn-outline-success ms-2" onclick="addToWatchlist('${group.products[0]?.product_id}')">
                                添加关注
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
    });
    
    container.innerHTML = html;
}

function renderProductCard(product) {
    const platformClass = product.platform === 'jd' ? 'platform-jd' : 'platform-tmall';
    const platformName = product.platform === 'jd' ? '京东' : '天猫';
    
    return `
        <div class="col-md-4 mb-3">
            <div class="card h-100 product-card position-relative">
                <span class="platform-badge ${platformClass}">${platformName}</span>
                ${product.image_url ? `
                    <img src="${product.image_url}" class="card-img-top" alt="${product.title}" 
                         onerror="this.src='data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22200%22 height=%22200%22><rect fill=%22%23ddd%22 width=%22200%22 height=%22200%22/><text x=%22100%22 y=%22110%22 text-anchor=%22middle%22 fill=%22%23999%22>暂无图片</text></svg>'">
                ` : ''}
                <div class="card-body">
                    <h6 class="card-title text-truncate" style="font-size: 0.875rem;" title="${product.title}">
                        ${product.title || '未知商品'}
                    </h6>
                    <div class="mb-2">
                        <span class="price-text">¥${product.price ? product.price.toFixed(2) : '-'}</span>
                        ${product.original_price ? `<span class="original-price ms-2">¥${product.original_price.toFixed(2)}</span>` : ''}
                    </div>
                    <div class="small text-muted">
                        ${product.sales ? `销量: ${formatSales(product.sales)}` : ''}
                    </div>
                    <div class="small text-muted">
                        ${product.shop ? `店铺: ${product.shop}` : ''}
                    </div>
                </div>
                <div class="card-footer bg-white border-top-0">
                    <a href="${product.product_url}" target="_blank" class="btn btn-sm btn-primary w-100">
                        去购买
                    </a>
                </div>
            </div>
        </div>
    `;
}

function formatSales(sales) {
    if (!sales) return '0';
    if (sales >= 10000) {
        return (sales / 10000).toFixed(1) + '万+';
    }
    return sales.toString() + '+';
}

function sortByPrice() {
    if (!matchedResults || matchedResults.length === 0) return;
    
    matchedResults.sort((a, b) => a.min_price - b.min_price);
    renderMatchedResults(matchedResults);
}

function sortBySales() {
    if (!matchedResults || matchedResults.length === 0) return;
    
    matchedResults.sort((a, b) => {
        const totalSalesA = a.products.reduce((sum, p) => sum + (p.sales || 0), 0);
        const totalSalesB = b.products.reduce((sum, p) => sum + (p.sales || 0), 0);
        return totalSalesB - totalSalesA;
    });
    renderMatchedResults(matchedResults);
}

function showComparisonChart() {
    if (!matchedResults || matchedResults.length === 0) {
        alert('暂无数据可展示');
        return;
    }
    
    const chartCard = document.getElementById('chartCard');
    chartCard.style.display = 'block';
    
    if (priceChart) {
        priceChart.destroy();
    }
    
    const ctx = document.getElementById('priceComparisonChart').getContext('2d');
    
    const labels = [];
    const minPrices = [];
    const maxPrices = [];
    const avgPrices = [];
    
    matchedResults.slice(0, 6).forEach(group => {
        labels.push(group.match_key?.substring(0, 15) || '商品');
        minPrices.push(group.min_price);
        maxPrices.push(group.max_price);
        avgPrices.push(group.avg_price);
    });
    
    priceChart = new Chart(ctx, {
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
                    text: '价格对比图表'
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
}

function showProductDetail(matchKey) {
    alert('商品详情功能开发中...');
}

function addToWatchlist(productId) {
    if (!productId) {
        alert('商品ID无效');
        return;
    }
    
    alert(`商品 ${productId} 已添加到关注列表`);
}
