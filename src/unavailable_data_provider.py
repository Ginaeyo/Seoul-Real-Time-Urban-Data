"""제공할 값이 없을 때 빈 UrbanData를 반환하는 공급자.

배포 사이트에서 실시간 값과 저장값을 모두 쓸 수 없을 때 마지막 대체 공급자로 사용한다.
시연용 값을 실제 값처럼 보여 주지 않기 위해 모든 측정값을 None으로 둔다.
"""
from congestion_levels import UNAVAILABLE
from data_provider import DataProvider
from place import Place
from urban_data import UrbanData


class UnavailableDataProvider(DataProvider):
    def get_data(self, place: Place) -> UrbanData:
        if not isinstance(place, Place):
            raise TypeError("place must be a Place object")
        return UrbanData(area_name=place.area_name, data_source=UNAVAILABLE)
