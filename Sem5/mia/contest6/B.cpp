#include <bits/stdc++.h>
using namespace std;

void solve()
{
    int n, p, k;
    cin >> n >> p >> k;
    string nums;
    vector<int> dp(n, 0);

    cin >> nums;
    int x, y;
    cin >> x >> y;
    for (int i = n - 1; i >= 0; i--)
    {
        if (i + k >= n)
        {
            dp[i] = (nums[i] == '0' ? 1 : 0);
        }
        else
        {
            dp[i] = dp[i + k] + (nums[i] == '0' ? 1 : 0);
        }
    }
    long long min_cost = LLONG_MAX;
    for (int i = 0; i <= n-p; i++)
    {
        long long cost = i * y + dp[i+p-1] * x;
        if (cost < min_cost)
        {
            min_cost = cost;
        }
    }
    cout << min_cost << endl;
}

int main()
{
    ios_base::sync_with_stdio(0);
    cin.tie(0);
    cout.tie(0);

    int z;
    cin >> z;
    while (z--)
    {
        solve();
    }
}
