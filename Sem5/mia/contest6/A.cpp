#include <bits/stdc++.h>
using namespace std;

void solve()
{
}

int main()
{
    ios_base::sync_with_stdio(0);
    cin.tie(0);
    cout.tie(0);

    int n, k;
    cin >> n >> k;
    vector<int> nums(n, 0);
    int min_sum = INT32_MAX;
    int min_ind = 0;
    int curr_sum = 0;
    int a;
    for (int i = 0; i < k; i++)
    {
        cin >> nums[i];
        curr_sum += nums[i];
    }
    min_sum = curr_sum;
    for (int i = k; i < n; i++)
    {

        cin >> nums[i];
        curr_sum = curr_sum - nums[i - k] + nums[i];
        if (curr_sum < min_sum)
        {
            min_sum = curr_sum;
            min_ind = i - k + 1;
        }
    }
    cout << min_ind + 1;
}