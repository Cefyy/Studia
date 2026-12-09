#include <bits/stdc++.h>
using namespace std;

void solve()
{
    int R,d;
    cin >> R >> d;
    int n;
    cin >> n;
    int cnt=0;
    for(int i=0;i<n;i++)
    {
        int x,y,r;
        cin >> x >> y >> r;
        long long dist = x*x + y*y;
        if(dist >= (R-d+r)*(R-d+r) && R - r >=0 && (dist) <= (R-r)*(R-r))
        {
            cnt++;
        }
    }
    cout << cnt << "\n";
}

int main()
{
    ios_base::sync_with_stdio(0);
    cin.tie(0);
    cout.tie(0);

    solve();
}