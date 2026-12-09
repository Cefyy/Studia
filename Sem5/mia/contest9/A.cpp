#include <bits/stdc++.h>
using namespace std;

void solve()
{
    int n,k;
    cin >> n >> k;
    vector<pair<int,int>> good_segments;
    for(int i=0;i<n;i++)
    {
        int a,b;
        cin >> a >> b;
        if(a<=k && b>=k)
        {
            good_segments.push_back({a,b});
        }
    }
    int sz = good_segments.size();
    bool end=false,start=false;
    for(int i=0;i<sz;i++)
    {
        if(good_segments[i].first == k)
        {
            start= true;
        }
        if(good_segments[i].second==k)
        {
            end=true;
        }
    }
    if(end && start)
    {
        cout << "YES" << "\n";
    }
    else
    {
        cout << "No" << "\n";
    }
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